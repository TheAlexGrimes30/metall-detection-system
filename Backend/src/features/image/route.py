from typing import Annotated, Self

from fastapi import APIRouter, Depends, HTTPException, Response, UploadFile

from ...shared.dependency.settings import StorageSettingsDependency
from .dto import *
from .service import *

image_router = APIRouter(prefix='/image', tags=['image'])


def _get_image_controller(
    image_service: Annotated[ImageService, Depends()],
) -> 'ImageController':
    return ImageController(image_service)


class ImageController:
    def __init__(self, image_service: ImageService):
        self._image_service = image_service

    # BEGIN: upload preprocessing
    @image_router.post('/upload', response_model=ImagePairUploadResponse)
    # END: upload preprocessing
    async def upload_image(
        self: Annotated[Self, Depends(_get_image_controller)],
        settings: StorageSettingsDependency,
        file: UploadFile
    ):
        if file.size is None or file.size > settings.max_file_size:
            return HTTPException(
                status_code=413,
                detail='File is too large'
            )
        try:
            image = await self._image_service.upload_image(file.file, settings)
        except InvalidImageException:
            raise HTTPException(
                status_code=415,
                detail='Invalid or unsupported image'
            )
        return image

    @image_router.get('/{image_id}')
    async def get_image(
        self: Annotated[Self, Depends(_get_image_controller)],
        image_id: str
    ):
        try:
            image_bytes = await self._image_service.get_image(image_id)
        except ImageServiceException:
            raise HTTPException(
                status_code=404,
                detail='Unknown image'
            )
        # BEGIN: upload preprocessing
        if image_bytes.getbuffer()[:6] == b'\x93NUMPY':
            return Response(
                content=image_bytes.getvalue(), media_type='application/octet-stream'
            )
        # END: upload preprocessing
        return Response(content=image_bytes.getvalue(), media_type='image/jpeg')
