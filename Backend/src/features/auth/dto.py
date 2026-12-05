from pydantic import BaseModel, ConfigDict


class Token(BaseModel):
    access_token: str


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str


__all__ = ['Token', 'UserResponse']
