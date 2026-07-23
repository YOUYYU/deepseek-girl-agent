import hashlib
import re
import secrets
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

import jwt
from jwt import InvalidTokenError
from pwdlib import PasswordHash

from .config import get_settings
from .errors import APIError

ACCESS_TOKEN_ALGORITHM = "HS256"
USERNAME_PATTERN = re.compile(r"^[a-z0-9_]{3,32}$")
password_hasher = PasswordHash.recommended()


@dataclass(frozen=True)
class RefreshTokenData:
    raw_token: str
    token_hash: str
    expires_at: datetime


def normalize_username(username: str) -> str:
    normalized = username.strip().casefold()
    if not USERNAME_PATTERN.fullmatch(normalized):
        raise APIError(
            422,
            "INVALID_USERNAME",
            "Username must be 3-32 lowercase letters, numbers, or underscores.",
        )
    return normalized


def validate_password(password: str) -> str:
    encoded = password.encode("utf-8")
    if len(password) < 8 or len(password) > 128 or len(encoded) > 512:
        raise APIError(422, "WEAK_PASSWORD", "Password must contain 8-128 characters.")
    return password


def hash_password(password: str) -> str:
    return password_hasher.hash(validate_password(password))


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return password_hasher.verify(password, password_hash)
    except (ValueError, TypeError):
        return False


def create_access_token(user_id: uuid.UUID) -> str:
    settings = get_settings()
    now = datetime.now(UTC)
    payload = {
        "sub": str(user_id),
        "type": "access",
        "jti": str(uuid.uuid4()),
        "iss": settings.jwt_issuer,
        "aud": settings.jwt_audience,
        "iat": now,
        "exp": now + timedelta(minutes=settings.access_token_minutes),
    }
    return jwt.encode(payload, settings.secret_key, algorithm=ACCESS_TOKEN_ALGORITHM)


def decode_access_token(token: str) -> uuid.UUID:
    settings = get_settings()
    try:
        payload = jwt.decode(
            token,
            settings.secret_key,
            algorithms=[ACCESS_TOKEN_ALGORITHM],
            issuer=settings.jwt_issuer,
            audience=settings.jwt_audience,
            options={"require": ["sub", "type", "jti", "iss", "aud", "iat", "exp"]},
        )
        if payload.get("type") != "access":
            raise InvalidTokenError("invalid token type")
        return uuid.UUID(payload["sub"])
    except (InvalidTokenError, ValueError, TypeError, KeyError) as exc:
        raise APIError(401, "INVALID_ACCESS_TOKEN", "Authentication is required.") from exc


def create_refresh_token() -> RefreshTokenData:
    settings = get_settings()
    raw_token = secrets.token_urlsafe(48)
    return RefreshTokenData(
        raw_token=raw_token,
        token_hash=hash_refresh_token(raw_token),
        expires_at=datetime.now(UTC) + timedelta(days=settings.refresh_token_days),
    )


def hash_refresh_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()
