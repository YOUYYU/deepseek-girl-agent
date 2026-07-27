import httpx
import pytest
from cryptography.fernet import Fernet
from sqlalchemy import select

from app.config import get_settings
from app.database import session_factory
from app.key_crypto import (
    decrypt_api_key,
    encrypt_api_key,
    rotate_api_key_encryption,
)
from app.models import RefreshSession, User

ALLOWED_ORIGIN = "http://localhost:5173"


def _refresh_cookie(client: httpx.AsyncClient) -> str:
    return next(cookie.value for cookie in client.cookies.jar if cookie.name == "whale_refresh")


async def _register(
    client: httpx.AsyncClient, username: str = "alice", password: str = "correct-horse"
) -> tuple[str, dict[str, object]]:
    response = await client.post(
        "/api/auth/register", json={"username": username, "password": password}
    )
    assert response.status_code == 201, response.text
    body = response.json()
    return body["access_token"], body


@pytest.mark.asyncio
async def test_register_refresh_replay_and_logout(client: httpx.AsyncClient) -> None:
    access_token, body = await _register(client, username="Alice")
    assert body["user"]["username"] == "alice"
    assert body["user"]["model"] == "deepseek-v4-flash"
    assert body["user"]["api_key_configured"] is False
    assert body["user"]["onboarding_completed"] is False
    assert "whale_refresh" in client.cookies
    cookie = next(cookie for cookie in client.cookies.jar if cookie.name == "whale_refresh")
    assert cookie.path == "/api/auth"
    assert cookie.has_nonstandard_attr("HttpOnly")
    assert cookie.get_nonstandard_attr("SameSite").lower() == "lax"

    me = await client.get("/api/auth/me", headers={"Authorization": f"Bearer {access_token}"})
    assert me.status_code == 200
    assert me.headers["x-content-type-options"] == "nosniff"
    assert me.headers["cache-control"] == "no-store"

    onboarding = await client.put(
        "/api/auth/me/onboarding",
        headers={"Authorization": f"Bearer {access_token}"},
        json={"completed": True},
    )
    assert onboarding.status_code == 200
    assert onboarding.json()["onboarding_completed"] is True
    persisted = await client.get(
        "/api/auth/me", headers={"Authorization": f"Bearer {access_token}"}
    )
    assert persisted.json()["onboarding_completed"] is True

    old_refresh = _refresh_cookie(client)
    invalid_origin = await client.post(
        "/api/auth/refresh", headers={"Origin": "https://attacker.example"}
    )
    assert invalid_origin.status_code == 403

    refreshed = await client.post("/api/auth/refresh", headers={"Origin": ALLOWED_ORIGIN})
    assert refreshed.status_code == 200, refreshed.text
    new_refresh = _refresh_cookie(client)
    assert old_refresh != new_refresh
    assert old_refresh not in refreshed.text
    assert new_refresh not in refreshed.text

    client.cookies.clear()
    client.cookies.set("whale_refresh", old_refresh, path="/api/auth")
    replay = await client.post("/api/auth/refresh", headers={"Origin": ALLOWED_ORIGIN})
    assert replay.status_code == 401

    client.cookies.clear()
    client.cookies.set("whale_refresh", new_refresh, path="/api/auth")
    revoked_family = await client.post("/api/auth/refresh", headers={"Origin": ALLOWED_ORIGIN})
    assert revoked_family.status_code == 401

    login = await client.post(
        "/api/auth/login", json={"username": "alice", "password": "correct-horse"}
    )
    assert login.status_code == 200
    logout = await client.post("/api/auth/logout", headers={"Origin": ALLOWED_ORIGIN})
    assert logout.status_code == 204


@pytest.mark.asyncio
async def test_registration_and_login_failures_are_stable(
    client: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    await _register(client)
    duplicate = await client.post(
        "/api/auth/register", json={"username": "ALICE", "password": "another-password"}
    )
    assert duplicate.status_code == 409
    assert duplicate.json()["error"]["code"] == "USERNAME_TAKEN"

    weak = await client.post("/api/auth/register", json={"username": "bob", "password": "short"})
    assert weak.status_code == 422
    assert "short" not in weak.text

    wrong = await client.post(
        "/api/auth/login", json={"username": "missing", "password": "wrong-password"}
    )
    assert wrong.status_code == 401
    assert wrong.json()["error"]["code"] == "INVALID_CREDENTIALS"

    monkeypatch.setattr(get_settings(), "max_users", 1)
    capacity = await client.post(
        "/api/auth/register", json={"username": "bob", "password": "another-password"}
    )
    assert capacity.status_code == 503
    assert capacity.json()["error"]["code"] == "REGISTRATION_CAPACITY_REACHED"

    async with session_factory() as session:
        sessions = (await session.scalars(select(RefreshSession))).all()
        assert sessions
        assert all(len(item.token_hash) == 64 for item in sessions)


@pytest.mark.asyncio
async def test_settings_encrypt_key_and_account_deletion(
    client: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    access_token, _ = await _register(client)
    headers = {"Authorization": f"Bearer {access_token}"}
    raw_key = "user-owned-test-key-value"

    updated = await client.put(
        "/api/auth/me/settings",
        headers=headers,
        json={"model": "deepseek-v4-pro", "api_key": raw_key},
    )
    assert updated.status_code == 200, updated.text
    assert updated.json()["api_key_configured"] is True
    assert raw_key not in updated.text

    rejected_model = await client.put(
        "/api/auth/me/settings",
        headers=headers,
        json={"model": "arbitrary-model"},
    )
    assert rejected_model.status_code == 422

    observed: dict[str, str] = {}

    async def fake_post(self: httpx.AsyncClient, url: str, **kwargs: object) -> httpx.Response:
        del self
        observed["authorization"] = kwargs["headers"]["Authorization"]  # type: ignore[index]
        request = httpx.Request("POST", f"https://api.deepseek.com{url}")
        return httpx.Response(200, request=request, json={"choices": []})

    monkeypatch.setattr(httpx.AsyncClient, "post", fake_post)
    tested = await client.request("POST", "/api/auth/me/settings/test", headers=headers)
    assert tested.status_code == 200, tested.text
    assert observed["authorization"] == f"Bearer {raw_key}"
    assert raw_key not in tested.text
    assert "billed" in tested.json()["billing_notice"].lower()

    async with session_factory() as session:
        user = await session.scalar(select(User).where(User.username == "alice"))
        assert user is not None and user.encrypted_api_key is not None
        assert raw_key.encode() not in user.encrypted_api_key
        assert decrypt_api_key(user.encrypted_api_key) == raw_key

    deleted_key = await client.delete("/api/auth/me/settings/api-key", headers=headers)
    assert deleted_key.status_code == 204
    current = await client.get("/api/auth/me/settings", headers=headers)
    assert current.json()["api_key_configured"] is False

    deleted_account = await client.request(
        "DELETE",
        "/api/auth/me",
        headers=headers,
        json={"password": "correct-horse"},
    )
    assert deleted_account.status_code == 204, deleted_account.text
    assert (await client.get("/api/auth/me", headers=headers)).status_code == 401


@pytest.mark.asyncio
async def test_fernet_key_rotation_supports_previous_key(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    settings = get_settings()
    old_key = Fernet.generate_key().decode("ascii")
    new_key = Fernet.generate_key().decode("ascii")
    monkeypatch.setattr(settings, "fernet_key", old_key)
    monkeypatch.setattr(settings, "fernet_previous_keys", [])
    encrypted = encrypt_api_key("test-key-to-rotate-123456")

    monkeypatch.setattr(settings, "fernet_key", new_key)
    monkeypatch.setattr(settings, "fernet_previous_keys", [old_key])
    rotated = rotate_api_key_encryption(encrypted)

    assert decrypt_api_key(rotated) == "test-key-to-rotate-123456"
    assert Fernet(new_key.encode("ascii")).decrypt(rotated) == b"test-key-to-rotate-123456"
