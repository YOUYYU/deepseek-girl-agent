import asyncio

from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver

from ..checkpoints import checkpoint_url


async def setup_checkpoints() -> None:
    async with AsyncPostgresSaver.from_conn_string(checkpoint_url()) as saver:
        await saver.setup()


if __name__ == "__main__":
    asyncio.run(setup_checkpoints())
