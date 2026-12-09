from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel

InspectionStatus = Literal['Ожидание', 'В работе', 'Завершено', 'Ошибка']


class InspectionStatusResponse(BaseModel):
    id: int
    status: InspectionStatus


class InspectionListItem(InspectionStatusResponse):
    product: str | None
    line: str | None
    operator: str
    created_at: datetime
    completed_at: datetime | None
    duration_seconds: float | None
    image_in_id: UUID | None
    image_out_id: UUID | None


class InspectionDefectResponse(BaseModel):
    type: str
    confidence: float
    box: tuple[int, int, int, int]


class InspectionResultResponse(BaseModel):
    id: int
    image_in_id: UUID | None
    image_out_id: UUID | None
    completed_at: datetime
    duration_seconds: float | None
    ml_model_id: int | None
    defects: list[InspectionDefectResponse]
    box_unit: Literal['px'] = 'px'
