from fastapi import APIRouter, Depends, Security
from app.core.auth import get_current_user, security


router = APIRouter(
    tags=["docco"],
    responses={404: {"description": "Not found"}}
)


@router.get("/", dependencies=[Security(security)])
async def docco(
    current_user = Depends(get_current_user)
):
    """
    메인 페이지 - 현재 로그인한 사용자 정보 반환
    """
    return {
        "message": "로그인 성공",
        "user": {
            "userId": current_user.userId,
            "name": current_user.name,
            "email": current_user.email
        }
    }

