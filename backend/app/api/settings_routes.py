import httpx
from fastapi import APIRouter, Request, Response, status
from fastapi.concurrency import run_in_threadpool
from sqlalchemy import delete, select, update

from ..api.auth_routes import _clear_refresh_cookie
from ..auth import verify_password
from ..cache import get_redis
from ..catalog import get_model_catalog, validate_model
from ..chat_locks import UserOperationLock
from ..checkpoints import delete_conversation_checkpoints
from ..config import get_settings
from ..dependencies import CurrentUser, DatabaseSession
from ..errors import APIError
from ..key_crypto import decrypt_api_key, encrypt_api_key
from ..models import ChatRequest, Conversation, ConversationState, User
from ..schemas import (
    ContextPolicy,
    DeleteAccountRequest,
    SettingsResponse,
    SettingsTestResponse,
    SettingsUpdate,
)

router = APIRouter(prefix="/api/auth/me", tags=["account"])


def _settings_response(user: User) -> SettingsResponse:
    return SettingsResponse(
        api_key_configured=user.encrypted_api_key is not None,
        model=user.deepseek_model,
        models=get_model_catalog(),
    )


@router.get("/settings", response_model=SettingsResponse)
async def get_settings_route(user: CurrentUser) -> SettingsResponse:
    return _settings_response(user)


@router.put("/settings", response_model=SettingsResponse)
async def update_settings(
    payload: SettingsUpdate,
    user: CurrentUser,
    session: DatabaseSession,
) -> SettingsResponse:
    user.deepseek_model = validate_model(payload.model)
    if payload.api_key is not None:
        user.encrypted_api_key = encrypt_api_key(payload.api_key.get_secret_value())
    await session.commit()
    return _settings_response(user)


@router.get("/context", response_model=ContextPolicy)
async def get_context_policy(user: CurrentUser) -> ContextPolicy:
    return ContextPolicy.model_validate(user.context_policy)


@router.put("/context", response_model=ContextPolicy)
async def update_context_policy(
    payload: ContextPolicy,
    user: CurrentUser,
    session: DatabaseSession,
) -> ContextPolicy:
    user.context_policy = payload.model_dump()
    await session.commit()
    return payload


@router.post("/settings/test", response_model=SettingsTestResponse)
async def test_settings(user: CurrentUser) -> SettingsTestResponse:
    if user.encrypted_api_key is None:
        raise APIError(422, "API_KEY_REQUIRED", "Add a DeepSeek API key first.")

    settings = get_settings()
    api_key = decrypt_api_key(user.encrypted_api_key)
    payload = {
        "model": validate_model(user.deepseek_model),
        "messages": [{"role": "user", "content": "Reply with OK."}],
        "max_tokens": 1,
        "stream": False,
    }
    try:
        async with httpx.AsyncClient(
            base_url=settings.deepseek_base_url,
            timeout=settings.upstream_timeout_seconds,
        ) as client:
            upstream = await client.post(
                "/chat/completions",
                headers={"Authorization": f"Bearer {api_key}"},
                json=payload,
            )
    except (httpx.TimeoutException, httpx.NetworkError) as exc:
        raise APIError(
            503,
            "DEEPSEEK_UNAVAILABLE",
            "DeepSeek could not be reached. Try again later.",
        ) from exc

    if upstream.status_code in {401, 403}:
        raise APIError(422, "DEEPSEEK_KEY_REJECTED", "DeepSeek rejected this API key.")
    if upstream.status_code == 402:
        raise APIError(
            402,
            "DEEPSEEK_BALANCE_REQUIRED",
            "The DeepSeek account needs available balance.",
        )
    if upstream.status_code == 429:
        raise APIError(429, "DEEPSEEK_RATE_LIMITED", "DeepSeek rate-limited this API key.")
    if upstream.is_error:
        raise APIError(
            502,
            "DEEPSEEK_REQUEST_FAILED",
            "DeepSeek did not accept the model test request.",
        )

    return SettingsTestResponse(
        status="ok",
        model=user.deepseek_model,
        billing_notice="DeepSeek billed this test directly to your API key.",
    )


@router.delete("/settings/api-key", status_code=status.HTTP_204_NO_CONTENT)
async def delete_api_key(user: CurrentUser, session: DatabaseSession) -> None:
    user.encrypted_api_key = None
    await session.commit()


@router.delete("/history", status_code=status.HTTP_204_NO_CONTENT)
async def delete_history(request: Request, user: CurrentUser, session: DatabaseSession) -> None:
    lock = UserOperationLock(get_redis(request), user.id)
    await lock.acquire()
    try:
        conversation_ids = list(
            await session.scalars(select(Conversation.id).where(Conversation.user_id == user.id))
        )
        await delete_conversation_checkpoints(conversation_ids)
        await session.execute(delete(ConversationState).where(ConversationState.user_id == user.id))
        await session.execute(delete(ChatRequest).where(ChatRequest.user_id == user.id))
        await session.execute(
            update(Conversation).where(Conversation.user_id == user.id).values(title="新对话")
        )
        await session.commit()
    finally:
        await lock.release()


@router.delete("", status_code=status.HTTP_204_NO_CONTENT)
async def delete_account(
    payload: DeleteAccountRequest,
    request: Request,
    response: Response,
    user: CurrentUser,
    session: DatabaseSession,
) -> None:
    password_matches = await run_in_threadpool(
        verify_password, payload.password.get_secret_value(), user.hashed_password
    )
    if not password_matches:
        raise APIError(401, "INVALID_CREDENTIALS", "Password is incorrect.")

    lock = UserOperationLock(get_redis(request), user.id)
    await lock.acquire()
    try:
        conversation_ids = list(
            await session.scalars(select(Conversation.id).where(Conversation.user_id == user.id))
        )
        await delete_conversation_checkpoints(conversation_ids)
        await session.delete(user)
        await session.commit()
        _clear_refresh_cookie(response)
    finally:
        await lock.release()
