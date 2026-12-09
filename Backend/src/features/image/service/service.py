from io import BytesIO
from typing import Annotated, BinaryIO, Self

from fastapi import Depends

from ....db.models.image import Image
from ....shared.dependency.settings.classes import StorageSettings
from ...auth.dependency import UserDependency
from ..repository import ImageRepository
from ..utils.image import *
from ..utils.uuid import is_uuid4
from .exceptions import *


def _get_image_service(
    image_repository: Annotated[ImageRepository, Depends()], user: UserDependency
) -> 'ImageService':
    return ImageService(image_repository, user)


class ImageService:
    def __init__(
        self,
        image_repository: Annotated[ImageRepository, Depends()],
        user: UserDependency,
    ):
        self._image_repository = image_repository
        self._user = user

    async def upload_image(
        self: Annotated[Self, Depends(_get_image_service)],
        file: BinaryIO,
        settings: StorageSettings,
    ) -> Image:
        if (image_bytes := read_image(file, settings)) is None:
            raise InvalidImageException
        return await self._image_repository.upload_image(image_bytes, self._user.id)

    async def get_image(
        self: Annotated[Self, Depends(_get_image_service)],
        image_id: str,
    ) -> BytesIO:
        if not is_uuid4(image_id) or not (
            image_bytes := await self._image_repository.get_image(
                image_id, self._user.id
            )
        ):
            raise ImageServiceException
        return image_bytes


__all__ = ['ImageService']
