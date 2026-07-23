from fastapi import Request
from redis.asyncio import Redis, from_url

from .config import get_settings


def create_redis_client() -> Redis:
    return from_url(get_settings().redis_url, encoding="utf-8", decode_responses=True)


def get_redis(request: Request) -> Redis:
    return request.app.state.redis
