import uuid

from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
from psycopg.errors import UndefinedTable
from sqlalchemy.engine import make_url

from .config import get_settings


def checkpoint_url() -> str:
    url = make_url(get_settings().database_url).set(drivername="postgresql")
    return url.render_as_string(hide_password=False)


async def delete_user_checkpoint(user_id: uuid.UUID) -> None:
    try:
        async with AsyncPostgresSaver.from_conn_string(checkpoint_url()) as saver:
            await saver.adelete_thread(str(user_id))
    except UndefinedTable:
        # Wave 2 can run before the independent LangGraph checkpoint setup.
        return
