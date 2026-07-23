import asyncio
from collections.abc import AsyncIterator


async def stream_chat_placeholder(message: str) -> AsyncIterator[str]:
    del message
    for token in ("Agent ", "integration ", "is ready for the next project wave."):
        await asyncio.sleep(0)
        yield token
