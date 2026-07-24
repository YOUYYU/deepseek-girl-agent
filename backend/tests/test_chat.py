import asyncio
import uuid
from contextlib import suppress

import httpx
import pytest
from sqlalchemy import func, select

from app.agent.graph import AgentStreamEvent
from app.chat_locks import ChatLease
from app.config import get_settings
from app.database import session_factory
from app.errors import APIError
from app.main import app
from app.models import ChatMessage, ChatRequest, ChatRequestStatus, ConversationState
from app.security import enforce_rate_limit


async def _access_token(client: httpx.AsyncClient) -> str:
    response = await client.post(
        "/api/auth/register",
        json={"username": "chat_user", "password": "correct-horse"},
    )
    assert response.status_code == 201, response.text
    return response.json()["access_token"]


@pytest.mark.asyncio
async def test_sse_request_is_idempotent_and_cached(
    client: httpx.AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def fake_stream(*args: object):
        del args
        for token in ("Mock ", "agent ", "reply."):
            yield AgentStreamEvent("token", token)
        yield AgentStreamEvent("summary", "Saved mock summary")

    monkeypatch.setattr("app.api.chat_routes.stream_agent_events", fake_stream)
    token = await _access_token(client)
    request_id = str(uuid.uuid4())
    headers = {"Authorization": f"Bearer {token}"}
    payload = {"message": "hello", "request_id": request_id}

    first = await client.post("/api/chat/stream", headers=headers, json=payload)
    assert first.status_code == 200, first.text
    assert "event: meta" in first.text
    assert "event: token" in first.text
    assert "event: done" in first.text
    assert '"cached": false' in first.text

    replay = await client.post("/api/chat/stream", headers=headers, json=payload)
    assert replay.status_code == 200, replay.text
    assert '"cached": true' in replay.text

    history = await client.get("/api/chat/history", headers=headers)
    assert history.status_code == 200, history.text
    history_body = history.json()
    assert [item["role"] for item in history_body["messages"]] == ["user", "assistant"]
    assert history_body["messages"][-1]["content"] == "Mock agent reply."
    assert history_body["next_cursor"] is None

    async with session_factory() as session:
        stored = await session.scalar(
            select(ChatRequest).where(ChatRequest.request_id == uuid.UUID(request_id))
        )
        assert stored is not None and stored.status == ChatRequestStatus.DONE
        count = await session.scalar(
            select(func.count())
            .select_from(ChatMessage)
            .where(ChatMessage.request_id == uuid.UUID(request_id))
        )
        assert count == 2
        conversation = await session.get(ConversationState, stored.user_id)
        assert conversation is not None
        assert conversation.summary == "Saved mock summary"
        assert conversation.summary_through_sequence == 2


@pytest.mark.asyncio
async def test_chat_validation_auth_and_redis_rate_limit(client: httpx.AsyncClient) -> None:
    request_id = str(uuid.uuid4())
    unauthorized = await client.post(
        "/api/chat/stream", json={"message": "hello", "request_id": request_id}
    )
    assert unauthorized.status_code == 401

    token = await _access_token(client)
    headers = {"Authorization": f"Bearer {token}"}
    invalid = await client.post(
        "/api/chat/stream",
        headers=headers,
        json={"message": "   ", "request_id": request_id},
    )
    assert invalid.status_code == 422

    missing_key = await client.post(
        "/api/chat/stream",
        headers=headers,
        json={"message": "hello", "request_id": str(uuid.uuid4())},
    )
    assert missing_key.status_code == 200
    assert '"code": "API_KEY_REQUIRED"' in missing_key.text

    redis = app.state.redis
    await enforce_rate_limit(
        redis, scope="test", identifier="same-user", limit=1, window_seconds=30
    )
    with pytest.raises(APIError) as exc_info:
        await enforce_rate_limit(
            redis, scope="test", identifier="same-user", limit=1, window_seconds=30
        )
    assert exc_info.value.status_code == 429


@pytest.mark.asyncio
async def test_chat_lease_heartbeat_preserves_global_and_user_locks(
    client: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    del client
    monkeypatch.setattr(get_settings(), "chat_lock_ttl_seconds", 2)
    redis = app.state.redis
    user_id = uuid.uuid4()
    lease = ChatLease(redis, user_id, uuid.uuid4())
    await lease.acquire()
    heartbeat = asyncio.create_task(lease.heartbeat())
    try:
        await asyncio.sleep(2.5)
        competing = ChatLease(redis, user_id, uuid.uuid4())
        with pytest.raises(APIError) as exc_info:
            await competing.acquire()
        assert exc_info.value.status_code == 409
        assert lease.lost.is_set() is False
    finally:
        heartbeat.cancel()
        with suppress(asyncio.CancelledError):
            await heartbeat
        await lease.release()
