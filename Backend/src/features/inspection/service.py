import logging
from datetime import UTC
from typing import Annotated
from uuid import UUID

from fastapi import Depends

from ...db.models.inspection import Inspection
from ...shared.dependency.storage import FileStorageDependency
from ..auth.dependency import UserDependency
from .dto import (
    InspectionDefectResponse,
    InspectionListItem,
    InspectionResultResponse,
    InspectionStatus,
    InspectionStatusResponse,
)
from .inference_process import InferenceProcessDependency
from .repository import InspectionRepository

logger = logging.getLogger(__name__)


class InspectionNotFound(Exception):
    pass


class InspectionNotFinished(Exception):
    pass


class InspectionService:
    def __init__(
        self,
        repository: Annotated[InspectionRepository, Depends()],
        user: UserDependency,
        inference_process: InferenceProcessDependency,
        storage: FileStorageDependency,
    ):
        self._repository = repository
        self._user = user
        self._inference_process = inference_process
        self._storage = storage

    async def initiate(self, image_id: UUID) -> int:
        owner_id = self._user.id
        inspection_id = await self._repository.initiate(image_id, owner_id)
        self._inference_process.submit(self._run_inference(inspection_id, image_id, owner_id))
        return inspection_id

    async def _run_inference(self, inspection_id: int, image_id: UUID, owner_id: int) -> None:
        try:
            async with InspectionRepository.background_session() as repository:
                preprocessed = await repository.read_preprocessed(
                    image_id, owner_id, self._storage
                )
            result = await self._inference_process.predict(preprocessed)
            async with InspectionRepository.background_session() as repository:
                await repository.save_result(
                    inspection_id, owner_id, result, self._storage
                )
        except Exception:
            logger.exception('YOLO inference failed for inspection %s', inspection_id)
            try:
                async with InspectionRepository.background_session() as repository:
                    await repository.mark_inference_failed(inspection_id, owner_id)
            except Exception:
                logger.exception('Could not record inference failure for inspection %s', inspection_id)

    async def _get_owned(self, inspection_id: int) -> Inspection:
        inspection = await self._repository.get_owned(inspection_id, self._user.id)
        if inspection is None:
            raise InspectionNotFound
        return inspection

    async def get_status(self, inspection_id: int) -> InspectionStatusResponse:
        inspection = await self._get_owned(inspection_id)
        return InspectionStatusResponse(id=inspection.id, status=self._status(inspection))

    @staticmethod
    def _status(inspection: Inspection) -> InspectionStatus:
        if inspection.dt_finished is not None:
            return 'Завершено'
        if inspection.inference_failed:
            return 'Ошибка'
        if inspection.image_in_id is not None:
            return 'В работе'
        return 'Ожидание'

    async def list_inspections(self) -> list[InspectionListItem]:
        inspections = await self._repository.list_owned(self._user.id)
        return [
            InspectionListItem(
                id=inspection.id,
                status=self._status(inspection),
                product=inspection.product,
                line=inspection.line,
                operator=self._user.name,
                created_at=inspection.dt_started.replace(tzinfo=UTC),
                completed_at=inspection.dt_finished.replace(tzinfo=UTC)
                if inspection.dt_finished is not None
                else None,
                duration_seconds=inspection.duration_seconds,
                image_in_id=inspection.image_in_id,
                image_out_id=inspection.image_out_id,
            )
            for inspection in inspections
        ]

    async def get_result(self, inspection_id: int) -> InspectionResultResponse:
        inspection = await self._get_owned(inspection_id)
        if inspection.dt_finished is None:
            raise InspectionNotFinished

        defects = await self._repository.get_defects(inspection.id)
        return InspectionResultResponse(
            id=inspection.id,
            image_in_id=inspection.image_in_id,
            image_out_id=inspection.image_out_id,
            completed_at=inspection.dt_finished.replace(tzinfo=UTC),
            duration_seconds=inspection.duration_seconds,
            ml_model_id=inspection.ml_model_id,
            defects=[
                InspectionDefectResponse(
                    type=label,
                    confidence=defect.confidence,
                    box=(defect.bbox_x, defect.bbox_y, defect.bbox_w, defect.bbox_h),
                )
                for defect, label in defects
            ],
        )
