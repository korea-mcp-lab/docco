from fastapi import Request, status
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.schemas.utils import ErrorResponse, ErrorDetail

async def validation_exception_handler(request: Request, exc: RequestValidationError):
    error_details = []
    for error in exc.errors():
        field = str(error["loc"][-1]) if error.get("loc") else "unknown"
        error_details.append(
            ErrorDetail(field=field, message=error["msg"])
        )
    
    return JSONResponse(
        status_code=status.HTTP_400_BAD_REQUEST, 
        content=ErrorResponse(
            code="AA01",
            message="잘못된 파라미터가 포함되었습니다.",
            errors=error_details
        ).model_dump() 
    )

async def http_exception_handler(request: Request, exc: StarletteHTTPException):    
    if exc.status_code == 401:
        code = "AC001"
        message = exc.detail or "유효한 자격증명이 제공되지 않았습니다."
    elif exc.status_code == 403:
        code = "AB002"
        message = exc.detail or "유효하지 않은 토큰입니다."
    elif exc.status_code == 404:
        code = "GE002" 
        message = exc.detail or "요청한 리소스를 찾을 수 없습니다."
    else:
        code = f"HTTP_{exc.status_code}"
        message = exc.detail or "HTTP 오류가 발생했습니다."

    return JSONResponse(
        status_code=exc.status_code,
        content=ErrorResponse(
            code=code,
            message=message
        ).model_dump()
    )

async def generic_exception_handler(request: Request, exc: Exception):
    print(f"Unhandled ERROR: {exc}") 
    
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content=ErrorResponse(
            code="SV001",
            message="서버 내부 오류가 발생했습니다."
        ).model_dump()
    )