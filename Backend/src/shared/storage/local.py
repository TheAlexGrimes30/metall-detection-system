import os
from io import BytesIO
from pathlib import Path

import aiofiles as aiof
from fastapi.concurrency import run_in_threadpool

from .meta import FileStorage


class LocalFileStorage(FileStorage):
    _root: Path

    def __init__(self, root: Path):
        self._root = root

    async def save(self, key: str, data: BytesIO) -> None:
        async with aiof.open(self._root / key, 'wb') as out:
            await out.write(data.getvalue())
            await out.flush()

    async def open(self, key: str) -> BytesIO:
        async with aiof.open(self._root / key, 'rb') as out:
            return BytesIO(await out.read())

    async def delete(self, key: str) -> None:
        await run_in_threadpool(os.remove, self._root / key)

    async def exists(self, key: str) -> bool:
        return await run_in_threadpool(os.path.exists, self._root / key)


__all__ = ['LocalFileStorage']
