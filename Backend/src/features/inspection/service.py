from datetime import UTC
from typing import Annotated
from uuid import UUID

from fastapi import Depends

from ...db.models.inspection import Inspection
from ..auth.dependency import UserDependency
from .dto import (
    InspectionDefectResponse,
    InspectionResultResponse,
    InspectionStatusResponse,
)
from .repository import InspectionRepository


class InspectionNotFound(Exception):
    pass


class InspectionNotFinished(Exception):
    pass


class InspectionService:
    def __init__(
        self,
        repository: Annotated[InspectionRepository, Depends()],
        user: UserDependency,
    ):
        self._repository = repository
        self._user = user

    async def initiate(self, image_id: UUID) -> int:
        return await self._repository.initiate(image_id, self._user.id)

    async def _get_owned(self, inspection_id: int) -> Inspection:
        inspection = await self._repository.get_owned(inspection_id, self._user.id)
        if inspection is None:
            raise InspectionNotFound
        return inspection

    async def get_status(self, inspection_id: int) -> InspectionStatusResponse:
        inspection = await self._get_owned(inspection_id)
        if inspection.dt_finished is not None:
            status = 'Завершено'
        elif inspection.image_in_id is not None:
            status = 'В работе'
        else:
            status = 'Ожидание'
        return InspectionStatusResponse(id=inspection.id, status=status)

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
