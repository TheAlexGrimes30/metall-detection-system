from io import BytesIO
from uuid import UUID, uuid4

from sqlalchemy import select

from ...db.models.image import Image, ImageType
from ...shared.dependency.session import SessionDependency
from ...shared.dependency.storage import FileStorageDependency
from ...shared.meta.repository import Repository


class ImageRepository(Repository):
    def __init__(
        self,
        session: SessionDependency,
        storage: FileStorageDependency,
    ):
        super().__init__(session)
        self._storage = storage

    @staticmethod
    def _generate_image_id() -> UUID:
        return uuid4()

    async def upload_image(self, data: BytesIO, user_id: int) -> Image:
        image_id = self._generate_image_id()
        await self._storage.save(str(image_id), data)

        image = Image(
            id=image_id,
            user_id=user_id,
            type=ImageType.ORIGINAL,
        )
        self._session.add(image)
        await self._session.commit()

        return image

    async def get_image(self, image_id: str, user_id: int) -> BytesIO | None:
        if (
            await self._session.scalar(
                select(Image).where(
                    Image.id == UUID(image_id), Image.user_id == user_id
                )
            )
            is None
        ):
            return None
        return await self._storage.open(image_id)


__all__ = ['ImageRepository']
