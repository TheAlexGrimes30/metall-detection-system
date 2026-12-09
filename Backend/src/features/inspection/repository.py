from contextlib import asynccontextmanager
from datetime import UTC, datetime
from io import BytesIO
from uuid import UUID, uuid4

from sqlalchemy import select, update
from sqlalchemy.dialects.postgresql import insert

from ...db.db_session import create_session
from ...db.models.defect import Defect
from ...db.models.defect_type import DefectType
from ...db.models.image import Image, ImageType
from ...db.models.image_payload import ImagePayload
from ...db.models.inspection import Inspection
from ...db.models.ml_model import MLModel
from ...shared.dependency.session import SessionDependency
from ...shared.meta.repository import Repository
from ...shared.storage.meta import FileStorage
from .yolo_worker import MODEL_NAME, YoloResult


class InspectionRepository(Repository):
    def __init__(self, session: SessionDependency):
        super().__init__(session)

    @classmethod
    @asynccontextmanager
    async def background_session(cls):
        async with create_session() as session:
            yield cls(session)

    async def initiate(self, image_id: UUID, owner_id: int) -> int:
        inspection = Inspection(image_in_id=image_id, owner_id=owner_id)
        self._session.add(inspection)
        await self._session.flush()
        inspection_id = inspection.id
        await self._session.commit()
        return inspection_id

    async def get_owned(self, inspection_id: int, owner_id: int) -> Inspection | None:
        return await self._session.scalar(
            select(Inspection).where(
                Inspection.id == inspection_id,
                Inspection.owner_id == owner_id,
                Inspection.is_deleted.is_(False),
            )
        )

    async def list_owned(self, owner_id: int) -> list[Inspection]:
        inspections = await self._session.scalars(
            select(Inspection)
            .where(Inspection.owner_id == owner_id, Inspection.is_deleted.is_(False))
            .order_by(Inspection.dt_started.desc(), Inspection.id.desc())
        )
        return list(inspections)

    async def get_defects(self, inspection_id: int) -> list[tuple[Defect, str]]:
        rows = await self._session.execute(
            select(Defect, DefectType.type)
            .join(DefectType)
            .where(Defect.inspection_id == inspection_id, Defect.is_deleted.is_(False))
            .order_by(Defect.id)
        )
        return list(rows.tuples())

    async def read_preprocessed(self, image_id: UUID, owner_id: int, storage: FileStorage) -> bytes:
        image_id = await self._session.scalar(
            select(Image.id).where(
                Image.id == image_id,
                Image.user_id == owner_id,
                Image.type == ImageType.PREPROCESSED,
                Image.is_deleted.is_(False),
            )
        )
        if image_id is None:
            raise LookupError('Preprocessed image not found')
        return (await storage.open(str(image_id))).getvalue()

    async def save_result(
        self, inspection_id: int, owner_id: int, result: YoloResult, storage: FileStorage
    ) -> None:
        inspection = await self._session.scalar(
            select(Inspection)
            .where(
                Inspection.id == inspection_id,
                Inspection.owner_id == owner_id,
                Inspection.is_deleted.is_(False),
                Inspection.dt_finished.is_(None),
                Inspection.inference_failed.is_(False),
            )
            .with_for_update()
        )
        if inspection is None:
            return

        original_id = await self._session.scalar(
            select(Image.original_image_id).where(Image.id == inspection.image_in_id)
        )
        output = Image(
            id=uuid4(), user_id=owner_id, type=ImageType.RESULT, original_image_id=original_id,
        )
        model_id = await self._session.scalar(
            select(MLModel.id)
            .where(MLModel.name == MODEL_NAME, MLModel.is_deleted.is_(False))
            .order_by(MLModel.id.desc())
            .limit(1)
        )
        labels = sorted({detection.label for detection in result.detections})
        finished_at = datetime.now(UTC).replace(tzinfo=None)
        if labels:
            await self._session.execute(
                insert(DefectType)
                .values([{'type': label, 'dt_created': finished_at} for label in labels])
                .on_conflict_do_nothing(index_elements=[DefectType.type])
            )
            defect_types = await self._session.execute(
                select(DefectType.type, DefectType.id).where(DefectType.type.in_(labels))
            )
            type_ids = dict(defect_types.tuples().all())
            for detection in result.detections:
                x, y, width, height = detection.box
                self._session.add(Defect(
                    type_id=type_ids[detection.label],
                    inspection_id=inspection_id,
                    confidence=detection.confidence,
                    bbox_x=x, bbox_y=y, bbox_w=width, bbox_h=height,
                ))

        inspection.image_out = output
        inspection.ml_model_id = model_id
        inspection.duration_seconds = result.duration_seconds
        inspection.dt_finished = finished_at
        key = str(output.id)
        try:
            await self._session.flush()
            self._session.add(ImagePayload(
                image_id=output.id,
                filename=f'{key}.jpg',
                media_type='image/jpeg',
                width=result.width,
                height=result.height,
                data=result.jpeg,
            ))
            await storage.save(key, BytesIO(result.jpeg))
            await self._session.commit()
        except BaseException:
            await self._session.rollback()
            try:
                await storage.delete(key)
            except FileNotFoundError:
                pass
            raise

    async def mark_inference_failed(self, inspection_id: int, owner_id: int) -> None:
        await self._session.execute(
            update(Inspection)
            .where(
                Inspection.id == inspection_id,
                Inspection.owner_id == owner_id,
                Inspection.is_deleted.is_(False),
                Inspection.dt_finished.is_(None),
            )
            .values(inference_failed=True)
        )
        await self._session.commit()
