from fastapi import Request, status
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.schemas.response import ErrorResponse, ErrorDetail
from app.core.error_codes import CommonErrorCode, AuthErrorCode

async def validation_exception_handler(request: Request, exc: RequestValidationError):
    error_details = []
    for error in exc.errors():
        field = str(error["loc"][-1]) if error.get("loc") else "unknown"
        error_details.append(
            ErrorDetail(field=field, message=error["msg"])
        )
    
    error_response = ErrorResponse(
        code=CommonErrorCode.INVALID_PARAMETER.value,
        message="잘못된 파라미터가 포함되었습니다.",
        errors=error_details
    )
    
    return JSONResponse(
        status_code=status.HTTP_400_BAD_REQUEST,
        content=error_response.model_dump()
    )

async def http_exception_handler(request: Request, exc: StarletteHTTPException):
    
    if exc.status_code == 401:
        code = AuthErrorCode.UNAUTHENTICATED.value
        message = exc.detail or "유효한 자격증명이 제공되지 않았습니다."
    elif exc.status_code == 403:
        code = AuthErrorCode.FORBIDDEN.value # (AB002 대신 AB003 사용)
        message = exc.detail or "접근 권한이 없습니다."
    elif exc.status_code == 404:
        code = CommonErrorCode.RESOURCE_NOT_FOUND.value
        message = exc.detail or "요청한 리소스를 찾을 수 없습니다."
    else:
        code = f"HTTP_{exc.status_code}"
        message = exc.detail or "HTTP 오류가 발생했습니다."

    error_response = ErrorResponse(code=code, message=message)

    return JSONResponse(
        status_code=exc.status_code,
        content=error_response.model_dump()
    )

async def generic_exception_handler(request: Request, exc: Exception):
    print(f"Unhandled ERROR: {exc}") 
    
    error_response = ErrorResponse(
        code=CommonErrorCode.SERVER_ERROR.value,
        message="서버 내부 오류가 발생했습니다."
    )
    
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content=error_response.model_dump()
    )