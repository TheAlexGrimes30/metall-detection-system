from typing import Annotated, Self

from fastapi import APIRouter, Depends
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm

from ...db.models.user import User
from ...shared.dependency.settings import AuthSettingsDependency
from ...shared.http_exceptions import credentials_error
from .dto import *
from .repository import *
from .service import *
from .utils.token import create_access_token

auth_router = APIRouter(prefix='/auth', tags=['auth'])
oauth2_scheme = OAuth2PasswordBearer(tokenUrl='auth/token')


def _get_auth_controller(
    auth_service: Annotated[AuthService, Depends()],
) -> 'AuthController':
    return AuthController(auth_service)


class AuthController:
    def __init__(self, auth_service: AuthService):
        self._auth_service = auth_service

    @auth_router.post('/token', response_model=Token)
    async def login(
        self: Annotated[Self, Depends(_get_auth_controller)],
        form: Annotated[OAuth2PasswordRequestForm, Depends()],
        settings: AuthSettingsDependency
    ):
        try:
            user = await self._auth_service.login_user(form)
        except AuthServiceException:
            raise credentials_error()
        return Token(access_token=create_access_token(user.id, settings))

    @auth_router.get('/me', response_model=UserResponse)
    async def me(
        self: Annotated[Self, Depends(_get_auth_controller)],
        user: Annotated[User, Depends(AuthService.get_current_user)],
    ):
        return user


__all__ = ['auth_router']
