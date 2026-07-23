import hashlib

from fastapi import Request
from redis.asyncio import Redis
from redis.exceptions import RedisError

from .config import get_settings
from .errors import APIError

RATE_LIMIT_SCRIPT = """
local current = redis.call('INCR', KEYS[1])
if current == 1 then
  redis.call('EXPIRE', KEYS[1], ARGV[1])
end
return {current, redis.call('TTL', KEYS[1])}
"""


def client_ip(request: Request) -> str:
    return request.client.host if request.client else "unknown"


def opaque_identifier(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


async def enforce_rate_limit(
    redis: Redis,
    *,
    scope: str,
    identifier: str,
    limit: int,
    window_seconds: int,
) -> None:
    key = f"rate:{scope}:{opaque_identifier(identifier)}"
    try:
        current, ttl = await redis.eval(RATE_LIMIT_SCRIPT, 1, key, window_seconds)
    except RedisError as exc:
        raise APIError(
            503,
            "RATE_LIMIT_UNAVAILABLE",
            "Request protection is temporarily unavailable.",
            headers={"Retry-After": "5"},
        ) from exc
    if int(current) > limit:
        retry_after = max(1, int(ttl))
        raise APIError(
            429,
            "RATE_LIMITED",
            "Too many requests. Try again later.",
            headers={"Retry-After": str(retry_after)},
        )


def require_allowed_origin(request: Request) -> None:
    origin = request.headers.get("origin")
    if origin not in get_settings().cors_origins:
        raise APIError(403, "INVALID_ORIGIN", "This request origin is not allowed.")
