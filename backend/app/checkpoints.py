import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
from psycopg.errors import UndefinedTable
from psycopg_pool import AsyncConnectionPool
from sqlalchemy.engine import make_url

from .config import get_settings


def checkpoint_url() -> str:
    url = make_url(get_settings().database_url).set(drivername="postgresql")
    return url.render_as_string(hide_password=False)


@asynccontextmanager
async def checkpoint_saver() -> AsyncIterator[AsyncPostgresSaver]:
    pool = AsyncConnectionPool(
        conninfo=checkpoint_url(),
        min_size=1,
        max_size=5,
        open=False,
        kwargs={"autocommit": True, "prepare_threshold": 0},
    )
    await pool.open()
    try:
        saver = AsyncPostgresSaver(pool)
        await saver.setup()
        yield saver
    finally:
        await pool.close()


async def delete_conversation_checkpoint(conversation_id: uuid.UUID) -> None:
    try:
        async with AsyncPostgresSaver.from_conn_string(checkpoint_url()) as saver:
            await saver.adelete_thread(str(conversation_id))
    except UndefinedTable:
        # Wave 2 can run before the independent LangGraph checkpoint setup.
        return


async def delete_conversation_checkpoints(conversation_ids: list[uuid.UUID]) -> None:
    for conversation_id in conversation_ids:
        await delete_conversation_checkpoint(conversation_id)
