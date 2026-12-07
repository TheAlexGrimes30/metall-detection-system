from typing import Annotated

from fastapi import Depends

from .classes import *
from .getters import *

SettingsDependency = Annotated[Settings, Depends(get_settings)]

AuthSettingsDependency = Annotated[AuthSettings, Depends(get_auth_settings)]
StorageSettingsDependency = Annotated[StorageSettings, Depends(get_storage_settings)]

__all__ = [
    'AuthSettingsDependency',
    'SettingsDependency',
    'StorageSettingsDependency',
]
