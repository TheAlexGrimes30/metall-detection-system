from typing import Annotated

from fastapi import APIRouter, Depends
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm

from ...db.models.user import User
from ...shared.dependency import SessionDependency
from ...shared.http_exceptions import credentials_error
from .dto import *
from .repository import *
from .service import *
from .utils.token import create_access_token

router = APIRouter(prefix='/auth', tags=['auth'])
oauth2_scheme = OAuth2PasswordBearer(tokenUrl='auth/token')


class AuthRoute:
    def __init__(self, auth_service: Annotated[AuthService, Depends()]):
        self._auth_service = auth_service

    @router.post('/token', response_model=Token)
    async def login( 
        self, form: Annotated[OAuth2PasswordRequestForm, Depends()], session: SessionDependency,
    ):
        try:
            user = await self._auth_service.login_user(form)
        except AuthServiceException:
            raise credentials_error()
        return Token(access_token=create_access_token(user.id))

    @router.get('/me', response_model=UserResponse)
    async def me(self, user: Annotated[User, Depends(AuthService.get_current_user)]):
        return user
