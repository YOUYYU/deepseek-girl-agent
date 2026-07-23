import asyncio
import secrets
import time
import uuid

from redis.asyncio import Redis
from redis.exceptions import RedisError

from .config import get_settings
from .errors import APIError

GLOBAL_ACQUIRE_SCRIPT = """
redis.call('ZREMRANGEBYSCORE', KEYS[1], '-inf', ARGV[1])
if redis.call('ZCARD', KEYS[1]) >= tonumber(ARGV[3]) then
  return 0
end
redis.call('ZADD', KEYS[1], ARGV[2], ARGV[4])
redis.call('EXPIRE', KEYS[1], tonumber(ARGV[5]))
return 1
"""

COMPARE_EXPIRE_SCRIPT = """
if redis.call('GET', KEYS[1]) == ARGV[1] then
  return redis.call('EXPIRE', KEYS[1], ARGV[2])
end
return 0
"""

COMPARE_DELETE_SCRIPT = """
if redis.call('GET', KEYS[1]) == ARGV[1] then
  return redis.call('DEL', KEYS[1])
end
return 0
"""

GLOBAL_REFRESH_SCRIPT = """
if redis.call('ZSCORE', KEYS[1], ARGV[1]) then
  redis.call('ZADD', KEYS[1], ARGV[2], ARGV[1])
  redis.call('EXPIRE', KEYS[1], ARGV[3])
  return 1
end
return 0
"""


class ChatLease:
    def __init__(self, redis: Redis, user_id: uuid.UUID, request_id: uuid.UUID) -> None:
        self.redis = redis
        self.settings = get_settings()
        self.owner = f"{user_id}:{request_id}:{secrets.token_hex(16)}"
        self.user_key = f"chat-lock:{user_id}"
        self.global_key = "chat-leases:global"
        self.lost = asyncio.Event()

    async def acquire(self) -> None:
        ttl = self.settings.chat_lock_ttl_seconds
        try:
            user_acquired = await self.redis.set(self.user_key, self.owner, nx=True, ex=ttl)
            if not user_acquired:
                raise APIError(409, "CHAT_ALREADY_RUNNING", "A chat request is already running.")

            now = int(time.time())
            global_acquired = await self.redis.eval(
                GLOBAL_ACQUIRE_SCRIPT,
                1,
                self.global_key,
                now,
                now + ttl,
                self.settings.max_concurrent_chats,
                self.owner,
                ttl * 2,
            )
            if not int(global_acquired):
                await self._release_user_lock()
                raise APIError(
                    503,
                    "CHAT_CAPACITY_REACHED",
                    "The chat service is busy. Try again shortly.",
                    headers={"Retry-After": "5"},
                )
        except APIError:
            raise
        except RedisError as exc:
            await self._best_effort_release()
            raise APIError(
                503,
                "CHAT_LOCK_UNAVAILABLE",
                "Chat protection is temporarily unavailable.",
                headers={"Retry-After": "5"},
            ) from exc

    async def heartbeat(self) -> None:
        ttl = self.settings.chat_lock_ttl_seconds
        interval = max(1, ttl // 3)
        try:
            while True:
                await asyncio.sleep(interval)
                user_refreshed = await self.redis.eval(
                    COMPARE_EXPIRE_SCRIPT,
                    1,
                    self.user_key,
                    self.owner,
                    ttl,
                )
                if not int(user_refreshed):
                    self.lost.set()
                    return
                global_refreshed = await self.redis.eval(
                    GLOBAL_REFRESH_SCRIPT,
                    1,
                    self.global_key,
                    self.owner,
                    int(time.time()) + ttl,
                    ttl * 2,
                )
                if not int(global_refreshed):
                    self.lost.set()
                    return
        except asyncio.CancelledError:
            raise
        except RedisError:
            self.lost.set()

    async def release(self) -> None:
        await self._best_effort_release()

    async def _release_user_lock(self) -> None:
        await self.redis.eval(COMPARE_DELETE_SCRIPT, 1, self.user_key, self.owner)

    async def _best_effort_release(self) -> None:
        try:
            await self._release_user_lock()
            await self.redis.zrem(self.global_key, self.owner)
        except RedisError:
            return


class UserOperationLock:
    def __init__(self, redis: Redis, user_id: uuid.UUID) -> None:
        self.redis = redis
        self.key = f"chat-lock:{user_id}"
        self.owner = f"account-operation:{secrets.token_hex(16)}"

    async def acquire(self) -> None:
        try:
            acquired = await self.redis.set(self.key, self.owner, nx=True, ex=60)
        except RedisError as exc:
            raise APIError(
                503,
                "CHAT_LOCK_UNAVAILABLE",
                "Account protection is temporarily unavailable.",
            ) from exc
        if not acquired:
            raise APIError(409, "CHAT_ALREADY_RUNNING", "Wait for the current chat to finish.")

    async def release(self) -> None:
        try:
            await self.redis.eval(COMPARE_DELETE_SCRIPT, 1, self.key, self.owner)
        except RedisError:
            return
