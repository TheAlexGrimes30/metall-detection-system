from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class ImageUploadResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    user_id: int
    type: int
    dt_uploaded: datetime


# BEGIN: upload preprocessing
class ImagePairUploadResponse(BaseModel):
    original: ImageUploadResponse
    preprocessed: ImageUploadResponse
    inspection_id: int


__all__ = ['ImagePairUploadResponse', 'ImageUploadResponse']
# END: upload preprocessing
