from pydantic import BaseModel, Field
from typing import TypeVar, Generic

T = TypeVar('T')

class SuccessResponse(BaseModel, Generic[T]):
    status: str = Field(default="SUCCESS")
    data: T | dict = Field(default_factory=dict)