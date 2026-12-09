from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel


class InspectionStatusResponse(BaseModel):
    id: int
    status: Literal['Ожидание', 'В работе', 'Завершено']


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
