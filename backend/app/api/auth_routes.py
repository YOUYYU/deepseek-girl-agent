import uuid
from datetime import UTC, datetime

from fastapi import APIRouter, Cookie, Request, Response, status
from fastapi.concurrency import run_in_threadpool
from sqlalchemy import func, select, text, update
from sqlalchemy.exc import IntegrityError

from ..auth import (
    create_access_token,
    create_refresh_token,
    hash_password,
    hash_refresh_token,
    normalize_username,
    verify_password,
)
from ..cache import get_redis
from ..catalog import default_model
from ..config import get_settings
from ..context_policy import default_context_policy
from ..dependencies import CurrentUser, DatabaseSession
from ..errors import APIError
from ..models import RefreshSession, User
from ..presets import conversation_from_preset, create_default_preset
from ..schemas import AuthResponse, Credentials, OnboardingUpdate, UserPublic
from ..security import client_ip, enforce_rate_limit, require_allowed_origin

router = APIRouter(prefix="/api/auth", tags=["authentication"])
DUMMY_PASSWORD_HASH = hash_password("not-a-real-user-password")


def _public_user(user: User) -> UserPublic:
    return UserPublic(
        id=user.id,
        username=user.username,
        model=user.deepseek_model,
        timezone=user.timezone,
        api_key_configured=user.encrypted_api_key is not None,
        onboarding_completed=user.onboarding_completed,
        created_at=user.created_at,
    )


def _auth_response(user: User) -> AuthResponse:
    settings = get_settings()
    return AuthResponse(
        access_token=create_access_token(user.id),
        expires_in=settings.access_token_minutes * 60,
        user=_public_user(user),
    )


def _set_refresh_cookie(response: Response, raw_token: str, expires_at: datetime) -> None:
    settings = get_settings()
    response.set_cookie(
        key=settings.refresh_cookie_name,
        value=raw_token,
        max_age=settings.refresh_token_days * 86400,
        expires=expires_at,
        path="/api/auth",
        domain=settings.cookie_domain,
        secure=settings.cookie_secure,
        httponly=True,
        samesite="lax",
    )


def _clear_refresh_cookie(response: Response) -> None:
    settings = get_settings()
    response.delete_cookie(
        key=settings.refresh_cookie_name,
        path="/api/auth",
        domain=settings.cookie_domain,
        secure=settings.cookie_secure,
        httponly=True,
        samesite="lax",
    )


def _new_refresh_session(user_id: uuid.UUID, family_id: uuid.UUID | None = None):
    token = create_refresh_token()
    refresh_session = RefreshSession(
        user_id=user_id,
        token_hash=token.token_hash,
        family_id=family_id or uuid.uuid4(),
        expires_at=token.expires_at,
    )
    return token, refresh_session


@router.post("/register", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
async def register(
    payload: Credentials,
    request: Request,
    response: Response,
    session: DatabaseSession,
) -> AuthResponse:
    settings = get_settings()
    username = normalize_username(payload.username)
    redis = get_redis(request)
    await enforce_rate_limit(
        redis,
        scope="register-ip",
        identifier=client_ip(request),
        limit=settings.register_rate_limit,
        window_seconds=settings.auth_rate_window_seconds,
    )
    await enforce_rate_limit(
        redis,
        scope="register-user",
        identifier=username,
        limit=settings.register_rate_limit,
        window_seconds=settings.auth_rate_window_seconds,
    )
    password_hash = await run_in_threadpool(hash_password, payload.password.get_secret_value())
    user = User(
        id=uuid.uuid4(),
        username=username,
        hashed_password=password_hash,
        deepseek_model=default_model(),
        context_policy=default_context_policy(),
    )
    default_preset = create_default_preset(user)
    token, refresh_session = _new_refresh_session(user.id)

    try:
        async with session.begin():
            await session.execute(text("LOCK TABLE users IN SHARE ROW EXCLUSIVE MODE"))
            existing = await session.scalar(select(User.id).where(User.username == username))
            if existing is not None:
                raise APIError(409, "USERNAME_TAKEN", "That username is unavailable.")
            user_count = await session.scalar(select(func.count()).select_from(User))
            if user_count is not None and user_count >= settings.max_users:
                raise APIError(
                    503,
                    "REGISTRATION_CAPACITY_REACHED",
                    "Registration is temporarily unavailable.",
                )
            session.add(user)
            session.add(default_preset)
            await session.flush()
            session.add(conversation_from_preset(user, default_preset))
            session.add(refresh_session)
            await session.flush()
            await session.refresh(user)
    except IntegrityError as exc:
        constraint_name = getattr(exc.orig, "constraint_name", None)
        if constraint_name in {"users_username_key", "uq_users_username"}:
            raise APIError(409, "USERNAME_TAKEN", "That username is unavailable.") from exc
        raise

    _set_refresh_cookie(response, token.raw_token, token.expires_at)
    return _auth_response(user)


@router.post("/login", response_model=AuthResponse)
async def login(
    payload: Credentials,
    request: Request,
    response: Response,
    session: DatabaseSession,
) -> AuthResponse:
    settings = get_settings()
    try:
        username = normalize_username(payload.username)
    except APIError:
        username = ""

    redis = get_redis(request)
    await enforce_rate_limit(
        redis,
        scope="login-ip",
        identifier=client_ip(request),
        limit=settings.login_rate_limit,
        window_seconds=settings.auth_rate_window_seconds,
    )
    await enforce_rate_limit(
        redis,
        scope="login-user",
        identifier=username or "invalid",
        limit=settings.login_rate_limit,
        window_seconds=settings.auth_rate_window_seconds,
    )
    user = await session.scalar(select(User).where(User.username == username))
    candidate_hash = user.hashed_password if user is not None else DUMMY_PASSWORD_HASH
    password_matches = await run_in_threadpool(
        verify_password, payload.password.get_secret_value(), candidate_hash
    )
    if user is None or not user.is_active or not password_matches:
        raise APIError(401, "INVALID_CREDENTIALS", "Username or password is incorrect.")

    token, refresh_session = _new_refresh_session(user.id)
    session.add(refresh_session)
    await session.commit()
    _set_refresh_cookie(response, token.raw_token, token.expires_at)
    return _auth_response(user)


@router.post("/refresh", response_model=AuthResponse)
async def refresh(
    request: Request,
    response: Response,
    session: DatabaseSession,
    refresh_cookie: str | None = Cookie(default=None, alias=get_settings().refresh_cookie_name),
) -> AuthResponse:
    require_allowed_origin(request)
    settings = get_settings()
    if not refresh_cookie:
        raise APIError(401, "INVALID_REFRESH_TOKEN", "Sign in again to continue.")

    redis = get_redis(request)
    await enforce_rate_limit(
        redis,
        scope="refresh-ip",
        identifier=client_ip(request),
        limit=settings.refresh_rate_limit,
        window_seconds=settings.auth_rate_window_seconds,
    )
    await enforce_rate_limit(
        redis,
        scope="refresh-session",
        identifier=hash_refresh_token(refresh_cookie),
        limit=settings.refresh_rate_limit,
        window_seconds=settings.auth_rate_window_seconds,
    )

    now = datetime.now(UTC)
    new_token = None
    user = None
    invalid = False
    async with session.begin():
        stored = await session.scalar(
            select(RefreshSession)
            .where(RefreshSession.token_hash == hash_refresh_token(refresh_cookie))
            .with_for_update()
        )
        if stored is None:
            invalid = True
        elif stored.revoked_at is not None or stored.expires_at <= now:
            await session.execute(
                update(RefreshSession)
                .where(
                    RefreshSession.family_id == stored.family_id,
                    RefreshSession.revoked_at.is_(None),
                )
                .values(revoked_at=now)
            )
            invalid = True
        else:
            user = await session.get(User, stored.user_id)
            if user is None or not user.is_active:
                stored.revoked_at = now
                invalid = True
            else:
                new_token, replacement = _new_refresh_session(user.id, stored.family_id)
                session.add(replacement)
                await session.flush()
                stored.revoked_at = now
                stored.replaced_by_id = replacement.id

    if invalid or user is None or new_token is None:
        _clear_refresh_cookie(response)
        raise APIError(401, "INVALID_REFRESH_TOKEN", "Sign in again to continue.")

    _set_refresh_cookie(response, new_token.raw_token, new_token.expires_at)
    return _auth_response(user)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(
    request: Request,
    response: Response,
    session: DatabaseSession,
    refresh_cookie: str | None = Cookie(default=None, alias=get_settings().refresh_cookie_name),
) -> None:
    require_allowed_origin(request)
    if refresh_cookie:
        stored = await session.scalar(
            select(RefreshSession).where(
                RefreshSession.token_hash == hash_refresh_token(refresh_cookie)
            )
        )
        if stored is not None and stored.revoked_at is None:
            stored.revoked_at = datetime.now(UTC)
            await session.commit()
    _clear_refresh_cookie(response)


@router.get("/me", response_model=UserPublic)
async def me(user: CurrentUser) -> UserPublic:
    return _public_user(user)


@router.put("/me/onboarding", response_model=UserPublic)
async def update_onboarding(
    payload: OnboardingUpdate,
    user: CurrentUser,
    session: DatabaseSession,
) -> UserPublic:
    user.onboarding_completed = payload.completed
    await session.commit()
    await session.refresh(user)
    return _public_user(user)
