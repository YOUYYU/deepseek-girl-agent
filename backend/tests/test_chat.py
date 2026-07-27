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


async def _conversation_id(client: httpx.AsyncClient, token: str) -> str:
    response = await client.get(
        "/api/chat/conversations",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 200, response.text
    conversations = response.json()["conversations"]
    assert len(conversations) == 1
    return conversations[0]["id"]


@pytest.mark.asyncio
async def test_sse_request_is_idempotent_and_cached(
    client: httpx.AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def fake_stream(*args: object, **kwargs: object):
        del args, kwargs
        for token in ("Mock ", "agent ", "reply."):
            yield AgentStreamEvent("token", token)
        yield AgentStreamEvent(
            "summary",
            "Saved mock summary",
            summary_through_sequence=2,
        )

    monkeypatch.setattr("app.api.chat_routes.stream_agent_events", fake_stream)
    token = await _access_token(client)
    conversation_id = await _conversation_id(client, token)
    request_id = str(uuid.uuid4())
    headers = {"Authorization": f"Bearer {token}"}
    payload = {
        "conversation_id": conversation_id,
        "message": "hello",
        "request_id": request_id,
    }

    first = await client.post("/api/chat/stream", headers=headers, json=payload)
    assert first.status_code == 200, first.text
    assert "event: meta" in first.text
    assert "event: token" in first.text
    assert "event: done" in first.text
    assert '"cached": false' in first.text

    replay = await client.post("/api/chat/stream", headers=headers, json=payload)
    assert replay.status_code == 200, replay.text
    assert '"cached": true' in replay.text

    history = await client.get(
        f"/api/chat/history?conversation_id={conversation_id}", headers=headers
    )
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
        conversation = await session.get(ConversationState, uuid.UUID(conversation_id))
        assert conversation is not None
        assert conversation.summary == "Saved mock summary"
        assert conversation.summary_through_sequence == 2


@pytest.mark.asyncio
async def test_chat_validation_auth_and_redis_rate_limit(client: httpx.AsyncClient) -> None:
    request_id = str(uuid.uuid4())
    unauthorized = await client.post(
        "/api/chat/stream",
        json={
            "conversation_id": str(uuid.uuid4()),
            "message": "hello",
            "request_id": request_id,
        },
    )
    assert unauthorized.status_code == 401

    token = await _access_token(client)
    conversation_id = await _conversation_id(client, token)
    headers = {"Authorization": f"Bearer {token}"}
    invalid = await client.post(
        "/api/chat/stream",
        headers=headers,
        json={
            "conversation_id": conversation_id,
            "message": "   ",
            "request_id": request_id,
        },
    )
    assert invalid.status_code == 422

    missing_key = await client.post(
        "/api/chat/stream",
        headers=headers,
        json={
            "conversation_id": conversation_id,
            "message": "hello",
            "request_id": str(uuid.uuid4()),
        },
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
async def test_conversations_keep_history_isolated_and_can_be_deleted(
    client: httpx.AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def fake_stream(*args: object, **kwargs: object):
        del kwargs
        yield AgentStreamEvent("token", f"reply:{args[3]}")

    monkeypatch.setattr("app.api.chat_routes.stream_agent_events", fake_stream)
    token = await _access_token(client)
    headers = {"Authorization": f"Bearer {token}"}
    first_id = await _conversation_id(client, token)
    created = await client.post(
        "/api/chat/conversations",
        headers=headers,
        json={"title": "Second thread"},
    )
    assert created.status_code == 201, created.text
    second_id = created.json()["id"]

    for conversation_id, message in ((first_id, "first"), (second_id, "second")):
        streamed = await client.post(
            "/api/chat/stream",
            headers=headers,
            json={
                "conversation_id": conversation_id,
                "message": message,
                "request_id": str(uuid.uuid4()),
            },
        )
        assert streamed.status_code == 200, streamed.text
        assert f"reply:{message}" in streamed.text

    first_history = await client.get(
        f"/api/chat/history?conversation_id={first_id}", headers=headers
    )
    second_history = await client.get(
        f"/api/chat/history?conversation_id={second_id}", headers=headers
    )
    assert [item["content"] for item in first_history.json()["messages"]] == [
        "first",
        "reply:first",
    ]
    assert [item["content"] for item in second_history.json()["messages"]] == [
        "second",
        "reply:second",
    ]

    deleted = await client.delete(f"/api/chat/conversations/{first_id}", headers=headers)
    assert deleted.status_code == 204, deleted.text
    missing = await client.get(f"/api/chat/history?conversation_id={first_id}", headers=headers)
    assert missing.status_code == 404
    conversations = await client.get("/api/chat/conversations", headers=headers)
    assert [item["id"] for item in conversations.json()["conversations"]] == [second_id]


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
