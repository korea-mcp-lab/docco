from fastapi import Depends, HTTPException, status, Request
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.ext.asyncio import AsyncSession
from app.db.session import get_db_session
from app.crud import crud_auth
from app.core.jwt_utils import decode_access_token
from app.core.redis_client import get_redis_client

# Swagger UI용 보안 스키마 (선택적 - Swagger UI에서만 사용)
security = HTTPBearer(auto_error=False)


async def get_current_user(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(security),
    db: AsyncSession = Depends(get_db_session)
):
    """
    현재 인증된 사용자 반환 (의존성 함수)
    
    쿠키 또는 Authorization 헤더에서 JWT 토큰을 읽어 검증하고,
    Redis에서 토큰이 유효한지 확인한 후 사용자 정보를 반환합니다.
    """
    # 쿠키에서 토큰 읽기 (우선순위 1)
    token = request.cookies.get("access_token")
    
    # 쿠키에 없으면 Authorization 헤더에서 읽기 (Swagger UI 및 하위 호환성)
    if not token:
        if credentials:
            token = credentials.credentials
        else:
            auth_header = request.headers.get("Authorization")
            if auth_header and auth_header.startswith("Bearer "):
                token = auth_header.replace("Bearer ", "")
    
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="인증 토큰이 필요합니다. 쿠키 또는 Authorization 헤더를 확인해주세요.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    # 1. JWT 토큰 검증
    payload = decode_access_token(token)
    if payload is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="유효하지 않거나 만료된 토큰입니다.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    user_id = payload.get("user_id")
    if not user_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="토큰에 사용자 정보가 없습니다.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    # 2. Redis에서 토큰 확인
    redis_client = await get_redis_client()
    redis_key = user_id
    stored_token = await redis_client.get(redis_key)
    
    if stored_token != token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="로그인 세션이 만료되었거나 유효하지 않습니다.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    # 3. 사용자 정보 조회
    user = await crud_auth.get_user_by_user_id(db, user_id)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="사용자를 찾을 수 없습니다."
        )
    
    return user

