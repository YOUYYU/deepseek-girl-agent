import asyncio

from sqlalchemy import select

from ..database import session_factory
from ..key_crypto import rotate_api_key_encryption
from ..models import User


async def rotate_api_keys() -> None:
    async with session_factory() as session:
        users = await session.scalars(select(User).where(User.encrypted_api_key.is_not(None)))
        for user in users:
            if user.encrypted_api_key is not None:
                user.encrypted_api_key = rotate_api_key_encryption(user.encrypted_api_key)
        await session.commit()


if __name__ == "__main__":
    asyncio.run(rotate_api_keys())
