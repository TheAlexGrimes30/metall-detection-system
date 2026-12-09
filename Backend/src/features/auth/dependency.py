from typing import Annotated

from fastapi import Depends

from ...db.models.user import User
from .service import AuthService

UserDependency = Annotated[User, Depends(AuthService.get_current_user)]

__all__ = ['UserDependency']
