import uuid

import httpx
import pytest
from sqlalchemy import func, select

from app.agent.graph import AgentStreamEvent
from app.database import session_factory
from app.models import (
    ChatMessage,
    ChatRequest,
    Conversation,
    ConversationState,
    PromptPreset,
)


async def _register(client: httpx.AsyncClient, username: str) -> str:
    response = await client.post(
        "/api/auth/register",
        json={"username": username, "password": "correct-horse"},
    )
    assert response.status_code == 201, response.text
    return response.json()["access_token"]


async def _conversations(client: httpx.AsyncClient, token: str) -> list[dict[str, object]]:
    response = await client.get(
        "/api/chat/conversations",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 200, response.text
    return response.json()["conversations"]


@pytest.mark.asyncio
async def test_account_context_defaults_are_snapshotted_per_conversation(
    client: httpx.AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    token = await _register(client, "context_owner")
    headers = {"Authorization": f"Bearer {token}"}
    first = (await _conversations(client, token))[0]
    assert first["context_policy"]["mode"] == "auto"  # type: ignore[index]

    account_update = await client.put(
        "/api/auth/me/context",
        headers=headers,
        json={"mode": "cost_saver"},
    )
    assert account_update.status_code == 200, account_update.text
    assert account_update.json()["summary_trigger_tokens"] == 128_000

    still_first = (await _conversations(client, token))[0]
    assert still_first["context_policy"]["mode"] == "auto"  # type: ignore[index]
    second = await client.post(
        "/api/chat/conversations",
        headers=headers,
        json={"title": "省费用会话"},
    )
    assert second.status_code == 201, second.text
    assert second.json()["context_policy"]["mode"] == "cost_saver"

    first_id = uuid.UUID(str(first["id"]))
    me = await client.get("/api/auth/me", headers=headers)
    user_id = uuid.UUID(str(me.json()["id"]))
    async with session_factory() as session, session.begin():
        session.add(
            ConversationState(
                conversation_id=first_id,
                user_id=user_id,
                summary="old summary",
                summary_through_sequence=8,
            )
        )

    deleted: list[uuid.UUID] = []

    async def fake_delete_checkpoint(conversation_id: uuid.UUID) -> None:
        deleted.append(conversation_id)

    monkeypatch.setattr(
        "app.api.chat_routes.delete_conversation_checkpoint",
        fake_delete_checkpoint,
    )
    applied = await client.put(
        f"/api/chat/conversations/{first_id}/context",
        headers=headers,
        json={"use_default": True},
    )
    assert applied.status_code == 200, applied.text
    assert applied.json()["context_policy"]["mode"] == "cost_saver"
    assert deleted == [first_id]
    async with session_factory() as session:
        assert await session.get(ConversationState, first_id) is None


@pytest.mark.asyncio
async def test_secrets_are_rejected_before_chat_or_preset_persistence(
    client: httpx.AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    token = await _register(client, "secret_owner")
    headers = {"Authorization": f"Bearer {token}"}
    conversation_id = (await _conversations(client, token))[0]["id"]

    async def unexpected_stream(*args: object, **kwargs: object):
        del args, kwargs
        raise AssertionError("the model must not be called for a secret-bearing message")
        yield AgentStreamEvent("token", "unreachable")

    monkeypatch.setattr("app.api.chat_routes.stream_agent_events", unexpected_stream)
    rejected = await client.post(
        "/api/chat/stream",
        headers=headers,
        json={
            "conversation_id": conversation_id,
            "message": "api_key=sk-" + "test" * 8,
            "request_id": str(uuid.uuid4()),
        },
    )
    assert rejected.status_code == 422, rejected.text
    assert rejected.json()["error"]["code"] == "SECRET_DETECTED"

    preset_rejected = await client.post(
        "/api/presets",
        headers=headers,
        json={
            "name": "unsafe",
            "character_name": "tester",
            "main_prompt": "password=do-not-store-this",
        },
    )
    assert preset_rejected.status_code == 422, preset_rejected.text
    assert preset_rejected.json()["error"]["code"] == "SECRET_DETECTED"

    async with session_factory() as session:
        assert await session.scalar(select(func.count()).select_from(ChatRequest)) == 0
        assert await session.scalar(select(func.count()).select_from(ChatMessage)) == 0
        assert await session.scalar(select(func.count()).select_from(PromptPreset)) == 1


@pytest.mark.asyncio
async def test_presets_are_user_isolated_and_conversations_keep_snapshots(
    client: httpx.AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def fake_stream(*args: object, **kwargs: object):
        del args, kwargs
        yield AgentStreamEvent("token", "snapshot reply")

    monkeypatch.setattr("app.api.chat_routes.stream_agent_events", fake_stream)
    alice_token = await _register(client, "preset_alice")
    alice_headers = {"Authorization": f"Bearer {alice_token}"}
    created = await client.post(
        "/api/presets",
        headers=alice_headers,
        json={
            "name": "研究助手",
            "character_name": "小鲸",
            "main_prompt": "First snapshot prompt",
            "personality": "严谨",
            "scenario": "研究",
            "example_dialogue": "",
            "greeting": "你好",
        },
    )
    assert created.status_code == 201, created.text
    preset = created.json()
    conversation = await client.post(
        "/api/chat/conversations",
        headers=alice_headers,
        json={"title": "Snapshot", "preset_id": preset["id"]},
    )
    assert conversation.status_code == 201, conversation.text
    conversation_id = conversation.json()["id"]

    streamed = await client.post(
        "/api/chat/stream",
        headers=alice_headers,
        json={
            "conversation_id": conversation_id,
            "message": "keep this history",
            "request_id": str(uuid.uuid4()),
        },
    )
    assert streamed.status_code == 200, streamed.text

    updated_payload = {
        key: preset[key]
        for key in (
            "name",
            "character_name",
            "main_prompt",
            "personality",
            "scenario",
            "example_dialogue",
            "greeting",
        )
    }
    updated_payload["main_prompt"] = "Second snapshot prompt"
    updated = await client.put(
        f"/api/presets/{preset['id']}",
        headers=alice_headers,
        json=updated_payload,
    )
    assert updated.status_code == 200, updated.text
    assert updated.json()["revision"] == 2

    async with session_factory() as session:
        stored = await session.get(Conversation, uuid.UUID(conversation_id))
        assert stored is not None
        assert "First snapshot prompt" in stored.system_prompt
        assert stored.preset_revision == 1

    bob_token = await _register(client, "preset_bob")
    bob_headers = {"Authorization": f"Bearer {bob_token}"}
    bob_conversation_id = (await _conversations(client, bob_token))[0]["id"]
    assert (
        await client.get(f"/api/presets/{preset['id']}", headers=bob_headers)
    ).status_code == 404
    assert (
        await client.post(
            "/api/chat/conversations",
            headers=bob_headers,
            json={"title": "forbidden", "preset_id": preset["id"]},
        )
    ).status_code == 404
    assert (
        await client.put(
            f"/api/chat/conversations/{bob_conversation_id}/preset",
            headers=bob_headers,
            json={"preset_id": preset["id"]},
        )
    ).status_code == 404

    applied = await client.put(
        f"/api/chat/conversations/{conversation_id}/preset",
        headers=alice_headers,
        json={"preset_id": preset["id"]},
    )
    assert applied.status_code == 200, applied.text
    assert applied.json()["preset_revision"] == 2
    history = await client.get(
        f"/api/chat/history?conversation_id={conversation_id}",
        headers=alice_headers,
    )
    assert [message["content"] for message in history.json()["messages"]] == [
        "keep this history",
        "snapshot reply",
    ]
