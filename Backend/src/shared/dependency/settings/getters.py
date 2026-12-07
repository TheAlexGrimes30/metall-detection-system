from functools import lru_cache

from .classes import *


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()  # type: ignore


def get_auth_settings() -> AuthSettings:
    return get_settings().auth


def get_storage_settings() -> StorageSettings:
    return get_settings().storage
