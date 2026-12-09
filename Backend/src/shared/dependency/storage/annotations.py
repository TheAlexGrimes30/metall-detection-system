from typing import Annotated

from fastapi import Depends

from ...storage.meta import FileStorage
from .getters import *

FileStorageDependency = Annotated[FileStorage, Depends(get_file_storage)]

__all__ = ['FileStorageDependency']
