import asyncio
import json
import uuid
from contextlib import suppress
from datetime import UTC, datetime, timedelta
from typing import Annotated

from fastapi import APIRouter, Query, Request
from fastapi.responses import StreamingResponse
from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
from sqlalchemy import func, select

from ..agent.graph import stream_agent_events
from ..cache import get_redis
from ..chat_locks import ChatLease
from ..config import get_settings
from ..database import session_factory
from ..dependencies import CurrentUser
from ..errors import APIError
from ..models import (
    ChatMessage,
    ChatRequest,
    ChatRequestStatus,
    ConversationState,
    MessageRole,
    MessageStatus,
    User,
)
from ..schemas import ChatHistoryMessage, ChatHistoryResponse, ChatStreamRequest
from ..security import client_ip, enforce_rate_limit

router = APIRouter(prefix="/api/chat", tags=["chat"])


def _event(event: str, data: dict[str, object]) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


async def _find_request(user_id: uuid.UUID, request_id: uuid.UUID) -> ChatRequest | None:
    async with session_factory() as session:
        return await session.scalar(
            select(ChatRequest).where(
                ChatRequest.user_id == user_id,
                ChatRequest.request_id == request_id,
            )
        )


async def _mark_stale_request(chat_request: ChatRequest) -> None:
    settings = get_settings()
    stale_before = datetime.now(UTC) - timedelta(seconds=settings.chat_lock_ttl_seconds)
    updated_at = chat_request.updated_at
    if updated_at.tzinfo is None:
        updated_at = updated_at.replace(tzinfo=UTC)
    if chat_request.status == ChatRequestStatus.RUNNING and updated_at < stale_before:
        async with session_factory() as session:
            stored = await session.get(ChatRequest, chat_request.id)
            if stored is not None and stored.status == ChatRequestStatus.RUNNING:
                stored.status = ChatRequestStatus.INTERRUPTED
                stored.error_code = "STALE_REQUEST_RECOVERED"
                await session.commit()


async def _prepare_request(user: User, payload: ChatStreamRequest) -> ChatRequest:
    async with session_factory() as session, session.begin():
        stored = await session.scalar(
            select(ChatRequest)
            .where(
                ChatRequest.user_id == user.id,
                ChatRequest.request_id == payload.request_id,
            )
            .with_for_update()
        )
        if stored is not None:
            if stored.status == ChatRequestStatus.DONE:
                return stored
            if stored.status == ChatRequestStatus.RUNNING:
                raise APIError(409, "REQUEST_ALREADY_RUNNING", "This request is still running.")
            stored.status = ChatRequestStatus.RUNNING
            stored.error_code = None
            return stored

        await session.execute(select(func.pg_advisory_xact_lock(user.id.int & ((1 << 63) - 1))))
        next_sequence = (
            await session.scalar(
                select(func.coalesce(func.max(ChatMessage.sequence), 0)).where(
                    ChatMessage.user_id == user.id
                )
            )
            or 0
        ) + 1
        stored = ChatRequest(
            user_id=user.id,
            request_id=payload.request_id,
            user_message=payload.message,
            status=ChatRequestStatus.RUNNING,
        )
        session.add(stored)
        await session.flush()
        session.add(
            ChatMessage(
                user_id=user.id,
                request_id=payload.request_id,
                role=MessageRole.USER,
                content=payload.message,
                sequence=next_sequence,
                status=MessageStatus.PENDING,
            )
        )
        await session.flush()
        return stored


async def _finish_request(
    user_id: uuid.UUID,
    request_id: uuid.UUID,
    final_content: str,
    summary: str | None,
) -> None:
    async with session_factory() as session, session.begin():
        stored = await session.scalar(
            select(ChatRequest)
            .where(
                ChatRequest.user_id == user_id,
                ChatRequest.request_id == request_id,
            )
            .with_for_update()
        )
        if stored is None:
            return
        user_message = await session.scalar(
            select(ChatMessage).where(
                ChatMessage.user_id == user_id,
                ChatMessage.request_id == request_id,
                ChatMessage.role == MessageRole.USER,
            )
        )
        if user_message is not None:
            user_message.status = MessageStatus.COMPLETED
        assistant_message = await session.scalar(
            select(ChatMessage).where(
                ChatMessage.user_id == user_id,
                ChatMessage.request_id == request_id,
                ChatMessage.role == MessageRole.ASSISTANT,
            )
        )
        if assistant_message is None:
            next_sequence = (
                await session.scalar(
                    select(func.coalesce(func.max(ChatMessage.sequence), 0)).where(
                        ChatMessage.user_id == user_id
                    )
                )
                or 0
            ) + 1
            assistant_message = ChatMessage(
                user_id=user_id,
                request_id=request_id,
                role=MessageRole.ASSISTANT,
                content=final_content,
                sequence=next_sequence,
                status=MessageStatus.COMPLETED,
            )
            session.add(assistant_message)
        stored.status = ChatRequestStatus.DONE
        stored.final_content = final_content
        stored.error_code = None
        if summary:
            conversation = await session.get(ConversationState, user_id)
            if conversation is None:
                conversation = ConversationState(user_id=user_id)
                session.add(conversation)
            conversation.summary = summary
            conversation.summary_through_sequence = assistant_message.sequence


async def _interrupt_request(
    user_id: uuid.UUID,
    request_id: uuid.UUID,
    code: str,
    *,
    status: ChatRequestStatus = ChatRequestStatus.INTERRUPTED,
) -> None:
    async with session_factory() as session, session.begin():
        stored = await session.scalar(
            select(ChatRequest)
            .where(
                ChatRequest.user_id == user_id,
                ChatRequest.request_id == request_id,
            )
            .with_for_update()
        )
        if stored is not None and stored.status == ChatRequestStatus.RUNNING:
            stored.status = status
            stored.error_code = code


async def _cached_stream(chat_request: ChatRequest):
    yield _event("meta", {"request_id": str(chat_request.request_id), "cached": True})
    if chat_request.final_content:
        yield _event("token", {"content": chat_request.final_content})
    yield _event("done", {"request_id": str(chat_request.request_id)})


async def _live_stream(
    request: Request,
    user: User,
    payload: ChatStreamRequest,
    lease: ChatLease,
    checkpointer: AsyncPostgresSaver,
):
    heartbeat = asyncio.create_task(lease.heartbeat())
    chunks: list[str] = []
    summary: str | None = None
    try:
        yield _event("meta", {"request_id": str(payload.request_id), "cached": False})
        async for agent_event in stream_agent_events(
            user,
            payload.request_id,
            payload.message,
            checkpointer,
        ):
            if lease.lost.is_set():
                raise RuntimeError("chat lease lost")
            if await request.is_disconnected():
                raise asyncio.CancelledError
            if agent_event.kind == "summary":
                summary = agent_event.content
                continue
            chunks.append(agent_event.content)
            yield _event("token", {"content": agent_event.content})
        final_content = "".join(chunks)
        if not final_content.strip():
            raise APIError(502, "EMPTY_MODEL_RESPONSE", "The model returned no answer.")
        await _finish_request(user.id, payload.request_id, final_content, summary)
        yield _event("done", {"request_id": str(payload.request_id)})
    except asyncio.CancelledError:
        await _interrupt_request(user.id, payload.request_id, "CLIENT_DISCONNECTED")
        raise
    except APIError as exc:
        await _interrupt_request(
            user.id,
            payload.request_id,
            exc.code,
            status=ChatRequestStatus.ERROR,
        )
        yield _event("error", {"code": exc.code, "message": exc.message})
    except Exception:
        await _interrupt_request(user.id, payload.request_id, "STREAM_INTERRUPTED")
        yield _event(
            "error",
            {"code": "STREAM_INTERRUPTED", "message": "The stream was interrupted."},
        )
    finally:
        heartbeat.cancel()
        with suppress(asyncio.CancelledError):
            await heartbeat
        await lease.release()


@router.get("/history", response_model=ChatHistoryResponse)
async def chat_history(
    user: CurrentUser,
    before_sequence: Annotated[int | None, Query(ge=1)] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
) -> ChatHistoryResponse:
    filters = [
        ChatMessage.user_id == user.id,
        ChatMessage.status == MessageStatus.COMPLETED,
        ChatMessage.role.in_([MessageRole.USER, MessageRole.ASSISTANT]),
    ]
    if before_sequence is not None:
        filters.append(ChatMessage.sequence < before_sequence)

    async with session_factory() as session:
        rows = (
            await session.scalars(
                select(ChatMessage)
                .where(*filters)
                .order_by(ChatMessage.sequence.desc())
                .limit(limit + 1)
            )
        ).all()

    has_more = len(rows) > limit
    page = rows[:limit]
    next_cursor = page[-1].sequence if has_more and page else None
    return ChatHistoryResponse(
        messages=[
            ChatHistoryMessage(
                id=item.id,
                role=item.role.value,
                content=item.content,
                sequence=item.sequence,
                created_at=item.created_at,
            )
            for item in reversed(page)
        ],
        next_cursor=next_cursor,
    )


@router.post("/stream")
async def stream_chat(
    payload: ChatStreamRequest,
    request: Request,
    user: CurrentUser,
) -> StreamingResponse:
    normalized_message = payload.message.strip()
    if not normalized_message or len(normalized_message.encode("utf-8")) > 12000:
        raise APIError(422, "INVALID_MESSAGE", "The message is empty or too long.")
    payload.message = normalized_message

    existing = await _find_request(user.id, payload.request_id)
    if existing is not None:
        await _mark_stale_request(existing)
        existing = await _find_request(user.id, payload.request_id)
        if existing is not None and existing.status == ChatRequestStatus.DONE:
            return StreamingResponse(
                _cached_stream(existing),
                media_type="text/event-stream",
                headers={"X-Accel-Buffering": "no"},
            )
        if existing is not None and existing.status == ChatRequestStatus.RUNNING:
            raise APIError(409, "REQUEST_ALREADY_RUNNING", "This request is still running.")

    settings = get_settings()
    redis = get_redis(request)
    if existing is None:
        await enforce_rate_limit(
            redis,
            scope="chat-daily",
            identifier=str(user.id),
            limit=settings.daily_messages_per_user,
            window_seconds=86400,
        )
        await enforce_rate_limit(
            redis,
            scope="chat-daily-ip",
            identifier=client_ip(request),
            limit=settings.daily_messages_per_user,
            window_seconds=86400,
        )

    lease = ChatLease(redis, user.id, payload.request_id)
    await lease.acquire()
    try:
        prepared = await _prepare_request(user, payload)
    except Exception:
        await lease.release()
        raise

    if prepared.status == ChatRequestStatus.DONE:
        await lease.release()
        return StreamingResponse(
            _cached_stream(prepared),
            media_type="text/event-stream",
            headers={"X-Accel-Buffering": "no"},
        )
    return StreamingResponse(
        _live_stream(
            request,
            user,
            payload,
            lease,
            request.app.state.checkpointer,
        ),
        media_type="text/event-stream",
        headers={"X-Accel-Buffering": "no"},
    )
