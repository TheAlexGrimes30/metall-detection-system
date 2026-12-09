import os
from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class ConfigSection(BaseSettings):
    model_config = SettingsConfigDict(frozen=True, extra='forbid')


class AuthSettings(ConfigSection):
    jwt_secret_key: SecretStr
    algorithm: Literal['HS256'] = 'HS256'
    access_token_expire_secs: int = Field(default=86400, gt=0)


class StorageSettings(ConfigSection):
    path: Path
    backend: Literal['local'] = 'local'
    max_file_size: int = Field(default=1_073_741_824, gt=0)  # 1 GB
    max_image_pixels: int = Field(default=20_000_000, gt=0)


class Settings(ConfigSection):
    def __init__(self, *args, **kwargs):
        print('<Settings constructor>', os.environ, sep='\n')
        super().__init__(*args, **kwargs)

    debug: bool = False

    auth: AuthSettings
    storage: StorageSettings

    model_config = SettingsConfigDict(
        env_nested_delimiter='_',
        env_nested_max_split=1,
        frozen=True,
    )


__all__ = ['AuthSettings', 'Settings', 'StorageSettings']
