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
        yield AsyncPostgresSaver(pool)
    finally:
        await pool.close()


async def delete_user_checkpoint(user_id: uuid.UUID) -> None:
    try:
        async with AsyncPostgresSaver.from_conn_string(checkpoint_url()) as saver:
            await saver.adelete_thread(str(user_id))
    except UndefinedTable:
        # Wave 2 can run before the independent LangGraph checkpoint setup.
        return
