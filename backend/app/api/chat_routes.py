import asyncio
import json
import logging
import uuid
from contextlib import suppress
from datetime import UTC, datetime, timedelta
from typing import Annotated

from fastapi import APIRouter, Query, Request, Response, status
from fastapi.responses import StreamingResponse
from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
from sqlalchemy import func, select

from ..agent.graph import stream_agent_events
from ..cache import get_redis
from ..chat_locks import ChatLease, UserOperationLock
from ..checkpoints import delete_conversation_checkpoint
from ..config import get_settings
from ..database import session_factory
from ..dependencies import CurrentUser
from ..errors import APIError
from ..models import (
    ChatMessage,
    ChatRequest,
    ChatRequestStatus,
    Conversation,
    ConversationState,
    MessageRole,
    MessageStatus,
    PromptPreset,
    User,
)
from ..presets import compiled_prompt_for, conversation_from_preset
from ..schemas import (
    ApplyPresetRequest,
    ChatHistoryMessage,
    ChatHistoryResponse,
    ChatStreamRequest,
    ConversationContextUpdate,
    ConversationCreateRequest,
    ConversationListResponse,
    ConversationSummary,
)
from ..secret_detection import contains_secret
from ..security import client_ip, enforce_rate_limit

router = APIRouter(prefix="/api/chat", tags=["chat"])
logger = logging.getLogger(__name__)
DEFAULT_CONVERSATION_TITLE = "新对话"


def _event(event: str, data: dict[str, object]) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


def _conversation_summary(conversation: Conversation) -> ConversationSummary:
    return ConversationSummary(
        id=conversation.id,
        title=conversation.title,
        created_at=conversation.created_at,
        updated_at=conversation.updated_at,
        preset_id=conversation.preset_id,
        preset_name=conversation.preset_name,
        preset_revision=conversation.preset_revision,
        character_name=conversation.character_name,
        greeting=conversation.greeting,
        context_policy=conversation.context_policy,
    )


async def _owned_conversation(user_id: uuid.UUID, conversation_id: uuid.UUID) -> Conversation:
    async with session_factory() as session:
        conversation = await session.scalar(
            select(Conversation).where(
                Conversation.id == conversation_id,
                Conversation.user_id == user_id,
            )
        )
    if conversation is None:
        raise APIError(404, "CONVERSATION_NOT_FOUND", "That conversation does not exist.")
    return conversation


async def _find_request(
    user_id: uuid.UUID,
    conversation_id: uuid.UUID,
    request_id: uuid.UUID,
) -> ChatRequest | None:
    async with session_factory() as session:
        return await session.scalar(
            select(ChatRequest).where(
                ChatRequest.user_id == user_id,
                ChatRequest.conversation_id == conversation_id,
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
        conversation = await session.scalar(
            select(Conversation)
            .where(
                Conversation.id == payload.conversation_id,
                Conversation.user_id == user.id,
            )
            .with_for_update()
        )
        if conversation is None:
            raise APIError(404, "CONVERSATION_NOT_FOUND", "That conversation does not exist.")
        stored = await session.scalar(
            select(ChatRequest)
            .where(
                ChatRequest.user_id == user.id,
                ChatRequest.conversation_id == payload.conversation_id,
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
                    ChatMessage.conversation_id == payload.conversation_id
                )
            )
            or 0
        ) + 1
        stored = ChatRequest(
            user_id=user.id,
            conversation_id=payload.conversation_id,
            request_id=payload.request_id,
            user_message=payload.message,
            status=ChatRequestStatus.RUNNING,
        )
        session.add(stored)
        await session.flush()
        session.add(
            ChatMessage(
                user_id=user.id,
                conversation_id=payload.conversation_id,
                request_id=payload.request_id,
                role=MessageRole.USER,
                content=payload.message,
                sequence=next_sequence,
                status=MessageStatus.PENDING,
            )
        )
        if conversation.title == DEFAULT_CONVERSATION_TITLE:
            conversation.title = payload.message[:80]
        conversation.updated_at = func.now()
        await session.flush()
        return stored


async def _finish_request(
    user_id: uuid.UUID,
    conversation_id: uuid.UUID,
    request_id: uuid.UUID,
    final_content: str,
    summary: str | None,
    summary_through_sequence: int | None,
) -> None:
    async with session_factory() as session, session.begin():
        stored = await session.scalar(
            select(ChatRequest)
            .where(
                ChatRequest.user_id == user_id,
                ChatRequest.conversation_id == conversation_id,
                ChatRequest.request_id == request_id,
            )
            .with_for_update()
        )
        if stored is None:
            return
        user_message = await session.scalar(
            select(ChatMessage).where(
                ChatMessage.user_id == user_id,
                ChatMessage.conversation_id == conversation_id,
                ChatMessage.request_id == request_id,
                ChatMessage.role == MessageRole.USER,
            )
        )
        if user_message is not None:
            user_message.status = MessageStatus.COMPLETED
        assistant_message = await session.scalar(
            select(ChatMessage).where(
                ChatMessage.user_id == user_id,
                ChatMessage.conversation_id == conversation_id,
                ChatMessage.request_id == request_id,
                ChatMessage.role == MessageRole.ASSISTANT,
            )
        )
        if assistant_message is None:
            next_sequence = (
                await session.scalar(
                    select(func.coalesce(func.max(ChatMessage.sequence), 0)).where(
                        ChatMessage.conversation_id == conversation_id
                    )
                )
                or 0
            ) + 1
            assistant_message = ChatMessage(
                user_id=user_id,
                conversation_id=conversation_id,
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
        conversation = await session.get(Conversation, conversation_id)
        if conversation is not None:
            conversation.updated_at = func.now()
        if summary and summary_through_sequence is not None:
            state = await session.get(ConversationState, conversation_id)
            if state is None:
                state = ConversationState(
                    conversation_id=conversation_id,
                    user_id=user_id,
                    summary="",
                    summary_through_sequence=0,
                )
                session.add(state)
            if summary_through_sequence > state.summary_through_sequence:
                state.summary = summary
                state.summary_through_sequence = summary_through_sequence


async def _interrupt_request(
    user_id: uuid.UUID,
    conversation_id: uuid.UUID,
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
                ChatRequest.conversation_id == conversation_id,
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
    *,
    retry: bool,
):
    heartbeat = asyncio.create_task(lease.heartbeat())
    chunks: list[str] = []
    summary: str | None = None
    summary_through_sequence: int | None = None
    try:
        yield _event("meta", {"request_id": str(payload.request_id), "cached": False})
        async for agent_event in stream_agent_events(
            user,
            payload.conversation_id,
            payload.request_id,
            payload.message,
            checkpointer,
            retry=retry,
        ):
            if lease.lost.is_set():
                raise RuntimeError("chat lease lost")
            if await request.is_disconnected():
                raise asyncio.CancelledError
            if agent_event.kind == "summary":
                summary = agent_event.content
                summary_through_sequence = agent_event.summary_through_sequence
                continue
            if agent_event.kind == "context_notice":
                yield _event(
                    "context_notice",
                    {"trimmed_messages": agent_event.trimmed_messages},
                )
                continue
            chunks.append(agent_event.content)
            yield _event("token", {"content": agent_event.content})
        final_content = "".join(chunks)
        if not final_content.strip():
            raise APIError(502, "EMPTY_MODEL_RESPONSE", "The model returned no answer.")
        await _finish_request(
            user.id,
            payload.conversation_id,
            payload.request_id,
            final_content,
            summary,
            summary_through_sequence,
        )
        yield _event("done", {"request_id": str(payload.request_id)})
    except asyncio.CancelledError:
        await _interrupt_request(
            user.id,
            payload.conversation_id,
            payload.request_id,
            "CLIENT_DISCONNECTED",
        )
        raise
    except APIError as exc:
        await _interrupt_request(
            user.id,
            payload.conversation_id,
            payload.request_id,
            exc.code,
            status=ChatRequestStatus.ERROR,
        )
        yield _event("error", {"code": exc.code, "message": exc.message})
    except Exception:
        logger.exception(
            "Agent stream failed for user_id=%s request_id=%s",
            user.id,
            payload.request_id,
        )
        await _interrupt_request(
            user.id,
            payload.conversation_id,
            payload.request_id,
            "STREAM_INTERRUPTED",
        )
        yield _event(
            "error",
            {"code": "STREAM_INTERRUPTED", "message": "The stream was interrupted."},
        )
    finally:
        heartbeat.cancel()
        with suppress(asyncio.CancelledError):
            await heartbeat
        await lease.release()


@router.get("/conversations", response_model=ConversationListResponse)
async def list_conversations(user: CurrentUser) -> ConversationListResponse:
    async with session_factory() as session:
        conversations = (
            await session.scalars(
                select(Conversation)
                .where(Conversation.user_id == user.id)
                .order_by(Conversation.updated_at.desc(), Conversation.created_at.desc())
            )
        ).all()
    return ConversationListResponse(
        conversations=[_conversation_summary(conversation) for conversation in conversations]
    )


@router.post(
    "/conversations",
    response_model=ConversationSummary,
    status_code=status.HTTP_201_CREATED,
)
async def create_conversation(
    payload: ConversationCreateRequest,
    user: CurrentUser,
) -> ConversationSummary:
    title = " ".join(payload.title.split()) or DEFAULT_CONVERSATION_TITLE
    async with session_factory() as session, session.begin():
        count = await session.scalar(
            select(func.count()).select_from(Conversation).where(Conversation.user_id == user.id)
        )
        if count is not None and count >= get_settings().max_conversations_per_user:
            raise APIError(
                422,
                "CONVERSATION_LIMIT_REACHED",
                "Delete an older conversation before creating another.",
            )
        preset_filters = [PromptPreset.user_id == user.id]
        if payload.preset_id is None:
            preset_filters.append(PromptPreset.is_default.is_(True))
        else:
            preset_filters.append(PromptPreset.id == payload.preset_id)
        preset = await session.scalar(select(PromptPreset).where(*preset_filters))
        if preset is None:
            raise APIError(404, "PRESET_NOT_FOUND", "That preset does not exist.")
        conversation = conversation_from_preset(user, preset, title=title[:80])
        session.add(conversation)
        await session.flush()
        await session.refresh(conversation)
    return _conversation_summary(conversation)


@router.put("/conversations/{conversation_id}/context", response_model=ConversationSummary)
async def update_conversation_context(
    conversation_id: uuid.UUID,
    payload: ConversationContextUpdate,
    request: Request,
    user: CurrentUser,
) -> ConversationSummary:
    lock = UserOperationLock(get_redis(request), user.id)
    await lock.acquire()
    try:
        async with session_factory() as session, session.begin():
            conversation = await session.scalar(
                select(Conversation)
                .where(Conversation.id == conversation_id, Conversation.user_id == user.id)
                .with_for_update()
            )
            if conversation is None:
                raise APIError(404, "CONVERSATION_NOT_FOUND", "That conversation does not exist.")
            policy = user.context_policy if payload.use_default else payload.policy.model_dump()  # type: ignore[union-attr]
            conversation.context_policy = dict(policy)
            state = await session.get(ConversationState, conversation_id)
            if state is not None:
                await session.delete(state)
        await delete_conversation_checkpoint(conversation_id)
        async with session_factory() as session:
            refreshed = await session.get(Conversation, conversation_id)
            if refreshed is None:
                raise APIError(404, "CONVERSATION_NOT_FOUND", "That conversation does not exist.")
            return _conversation_summary(refreshed)
    finally:
        await lock.release()


@router.put("/conversations/{conversation_id}/preset", response_model=ConversationSummary)
async def apply_conversation_preset(
    conversation_id: uuid.UUID,
    payload: ApplyPresetRequest,
    request: Request,
    user: CurrentUser,
) -> ConversationSummary:
    lock = UserOperationLock(get_redis(request), user.id)
    await lock.acquire()
    try:
        async with session_factory() as session, session.begin():
            conversation = await session.scalar(
                select(Conversation)
                .where(Conversation.id == conversation_id, Conversation.user_id == user.id)
                .with_for_update()
            )
            preset = await session.scalar(
                select(PromptPreset).where(
                    PromptPreset.id == payload.preset_id,
                    PromptPreset.user_id == user.id,
                )
            )
            if conversation is None:
                raise APIError(404, "CONVERSATION_NOT_FOUND", "That conversation does not exist.")
            if preset is None:
                raise APIError(404, "PRESET_NOT_FOUND", "That preset does not exist.")
            conversation.preset_id = preset.id
            conversation.preset_name = preset.name
            conversation.preset_revision = preset.revision
            conversation.character_name = preset.character_name
            conversation.system_prompt = compiled_prompt_for(user, preset)
            conversation.greeting = preset.greeting
        await delete_conversation_checkpoint(conversation_id)
        async with session_factory() as session:
            refreshed = await session.get(Conversation, conversation_id)
            if refreshed is None:
                raise APIError(404, "CONVERSATION_NOT_FOUND", "That conversation does not exist.")
            return _conversation_summary(refreshed)
    finally:
        await lock.release()


@router.delete("/conversations/{conversation_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_conversation(
    conversation_id: uuid.UUID,
    request: Request,
    user: CurrentUser,
) -> Response:
    await _owned_conversation(user.id, conversation_id)
    lock = UserOperationLock(get_redis(request), user.id)
    await lock.acquire()
    try:
        await delete_conversation_checkpoint(conversation_id)
        async with session_factory() as session, session.begin():
            conversation = await session.scalar(
                select(Conversation).where(
                    Conversation.id == conversation_id,
                    Conversation.user_id == user.id,
                )
            )
            if conversation is not None:
                await session.delete(conversation)
    finally:
        await lock.release()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/history", response_model=ChatHistoryResponse)
async def chat_history(
    user: CurrentUser,
    conversation_id: uuid.UUID,
    before_sequence: Annotated[int | None, Query(ge=1)] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
) -> ChatHistoryResponse:
    await _owned_conversation(user.id, conversation_id)
    filters = [
        ChatMessage.user_id == user.id,
        ChatMessage.conversation_id == conversation_id,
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
        conversation_id=conversation_id,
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
    if contains_secret(normalized_message):
        raise APIError(422, "SECRET_DETECTED", "Remove secrets before sending this message.")
    await _owned_conversation(user.id, payload.conversation_id)

    existing = await _find_request(user.id, payload.conversation_id, payload.request_id)
    retry = existing is not None
    if existing is not None:
        await _mark_stale_request(existing)
        existing = await _find_request(user.id, payload.conversation_id, payload.request_id)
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
            retry=retry,
        ),
        media_type="text/event-stream",
        headers={"X-Accel-Buffering": "no"},
    )
