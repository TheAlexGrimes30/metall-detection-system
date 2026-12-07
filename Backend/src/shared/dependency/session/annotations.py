from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from .getters import *

SessionDependency = Annotated[AsyncSession, Depends(get_session)]

__all__ = ['SessionDependency']
