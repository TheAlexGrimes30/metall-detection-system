import os
from datetime import UTC, datetime, timedelta

import jwt

from ..constants import ACCESS_TOKEN_EXP_SECS


def get_secret_key() -> str:
    key = os.getenv('JWT_SECRET_KEY', '')
    if len(key) < 32:
        raise RuntimeError('Set JWT_SECRET_KEY to a random secret of at least 32 characters')
    return key


def create_access_token(user_id: int) -> str:
    now = datetime.now(UTC)
    return jwt.encode(
        {'sub': str(user_id), 'iat': now, 'exp': now + timedelta(minutes=ACCESS_TOKEN_EXP_SECS)},
        get_secret_key(),
        algorithm='HS256',
    )


__all__ = ['create_access_token', 'get_secret_key']
