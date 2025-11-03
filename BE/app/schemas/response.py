from pydantic import BaseModel, Field
from typing import TypeVar, Generic, List

T = TypeVar('T')

class SuccessResponse(BaseModel, Generic[T]):
    status: str = Field(default="SUCCESS")
    data: T | dict = Field(default_factory=dict)

class ErrorDetail(BaseModel):
    field: str
    message: str

class ErrorResponse(BaseModel):
    status: str = "ERROR"
    code: str
    message: str
    errors: List[ErrorDetail] = Field(default_factory=list)