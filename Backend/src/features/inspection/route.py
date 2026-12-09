from typing import Annotated, Self

from fastapi import APIRouter, Depends, HTTPException

from .dto import InspectionListItem, InspectionResultResponse, InspectionStatusResponse
from .service import (
    InspectionNotFinished,
    InspectionNotFound,
    InspectionService,
)

inspection_router = APIRouter(prefix='/inspections', tags=['inspections'])


def _get_inspection_controller(
    inspection_service: Annotated[InspectionService, Depends()],
) -> 'InspectionController':
    return InspectionController(inspection_service)


class InspectionController:
    def __init__(self, inspection_service: InspectionService):
        self._inspection_service = inspection_service

    @inspection_router.get('', response_model=list[InspectionListItem])
    async def list_inspections(
        self: Annotated[Self, Depends(_get_inspection_controller)],
    ):
        return await self._inspection_service.list_inspections()

    @inspection_router.get('/{inspection_id}/status', response_model=InspectionStatusResponse)
    async def get_status(
        self: Annotated[Self, Depends(_get_inspection_controller)],
        inspection_id: int,
    ):
        try:
            return await self._inspection_service.get_status(inspection_id)
        except InspectionNotFound:
            raise HTTPException(404, 'Инспекция не найдена')

    @inspection_router.get('/{inspection_id}/result', response_model=InspectionResultResponse)
    async def get_result(
        self: Annotated[Self, Depends(_get_inspection_controller)],
        inspection_id: int,
    ):
        try:
            return await self._inspection_service.get_result(inspection_id)
        except InspectionNotFound:
            raise HTTPException(404, 'Инспекция не найдена')
        except InspectionNotFinished:
            raise HTTPException(409, 'Инспекция ещё не завершена')
