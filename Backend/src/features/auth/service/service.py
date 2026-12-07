from typing import Annotated, Self

import jwt
from fastapi import Depends
from fastapi.concurrency import run_in_threadpool
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from jwt.exceptions import InvalidTokenError
from pwdlib import PasswordHash

from src.db.models.user import User

from ....shared.dependency.settings import AuthSettingsDependency
from ..repository import AuthRepository
from .exceptions import *

oauth2_scheme = OAuth2PasswordBearer(tokenUrl='auth/token')
password_hash = PasswordHash.recommended()


def _get_auth_service(
    auth_repository: Annotated[AuthRepository, Depends()],
) -> 'AuthService':
    return AuthService(auth_repository)


class AuthService:
    def __init__(self, auth_repository: Annotated[AuthRepository, Depends()]):
        self._auth_repository = auth_repository

    async def login_user(
        self: Annotated[Self, Depends(_get_auth_service)],
        form: OAuth2PasswordRequestForm,
    ) -> User:
        user = await self._auth_repository.get_user(form.username)
        valid = (
            await run_in_threadpool(
                password_hash.verify,
                form.password,
                user.password_hash,
            )
            if user
            else False
        )
        if not valid or user is None or user.is_deleted:
            raise AuthServiceInvalidUserException
        return user

    async def get_current_user(
        self: Annotated[Self, Depends(_get_auth_service)],
        token: Annotated[str, Depends(oauth2_scheme)],
        settings: AuthSettingsDependency,
    ) -> User:
        print(f'<get_current_user> {settings=}, {id(settings)=}')
        try:
            payload = jwt.decode(
                token,
                settings.jwt_secret_key.get_secret_value(),
                algorithms=[settings.algorithm],
                options={'require': ['sub', 'exp', 'iat']},
            )
            user_id = int(payload['sub'])
        except (InvalidTokenError, ValueError, TypeError):
            raise AuthServiceInvalidTokenException
        user = await self._auth_repository.get_user_by_id(user_id)
        if user is None or user.is_deleted:
            raise AuthServiceUnknownUserException
        return user
