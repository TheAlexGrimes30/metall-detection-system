from datetime import UTC, datetime, timedelta

import jwt

from ....shared.dependency.settings.classes import AuthSettings


def create_access_token(user_id: int, settings: AuthSettings) -> str:
    print(f'<create_access_token> {settings=}, {id(settings)=}')
    now = datetime.now(UTC)
    return jwt.encode(
        {
            'sub': str(user_id),
            'iat': now,
            'exp': now + timedelta(seconds=settings.access_token_expire_secs),
        },
        settings.jwt_secret_key.get_secret_value(),
        algorithm=settings.algorithm,
    )


__all__ = ['create_access_token']
