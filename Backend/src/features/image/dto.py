from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class ImageUploadResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    user_id: int
    type: int
    dt_uploaded: datetime


__all__ = ['ImageUploadResponse']
