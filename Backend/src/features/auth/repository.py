from sqlalchemy import select

from ...db.models.user import User
from ...shared.meta.repository import Repository


class AuthRepository(Repository):
    async def get_user_by_id(self, user_id: int) -> User | None:
        print(f'{self._session=}')
        return await self._session.get(User, user_id)

    async def get_user(self, username: str) -> User | None:
        return await self._session.scalar(select(User).where(User.name == username))


__all__ = ['AuthRepository']
