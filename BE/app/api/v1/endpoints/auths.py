from fastapi import APIRouter, Depends, Request, HTTPException, status
from fastapi.responses import RedirectResponse, JSONResponse
from urllib.parse import urlencode
from sqlalchemy.ext.asyncio import AsyncSession
from datetime import timedelta
import httpx
from app.db.session import get_db_session
from app.crud import crud_auth
from app.core.jwt_utils import create_access_token
from app.core.redis_client import get_redis_client
from app.core.config import get_setting
from app.core.auth import get_current_user
from app.schemas.response import SuccessResponse
from app.schemas.auths import UserRead, LogoutResponse
    
settings = get_setting()

router = APIRouter(
    tags=["auths"],
    responses={404: {"description": "Not found"}}
)

SSAFY_CLIENT_ID = settings.SSAFY_CLIENT_ID
SSAFY_CLIENT_SECRET = settings.SSAFY_CLIENT_SECRET
# ngrok 환경에서만 사용하는 리다이렉트 주소. ....free.dev 앞까지 전부 바꿔야함. (박심인)
SSAFY_REDIRECT_URI = settings.SSAFY_REDIRECT_URI
SSAFY_TOKEN_URL = settings.SSAFY_TOKEN_URL
SSAFY_USERINFO_URL = settings.SSAFY_USERINFO_URL
SSAFY_AUTH_URL = settings.SSAFY_AUTH_URL
SSAFY_USER_API_BASE = settings.SSAFY_USER_API_BASE
SSAFY_API_KEY = settings.SSAFY_API_KEY


@router.get("/login")
def login():
    params = {
        "client_id": SSAFY_CLIENT_ID,
        "redirect_uri": SSAFY_REDIRECT_URI,
        "response_type": "code",
    }
    url = f"{SSAFY_AUTH_URL}?{urlencode(params)}"
    return RedirectResponse(url=url, status_code=302)


@router.get("/login/callback")
async def callback(
    request: Request,
    db: AsyncSession = Depends(get_db_session)):
    code = request.query_params.get("code")
    if not code:
        raise HTTPException(status_code=400, detail="Missing code")

    async with httpx.AsyncClient() as client:
        # code → token 교환
        token_res = await client.post(
            SSAFY_TOKEN_URL,
            data={
                "grant_type": "authorization_code",
                "client_id": SSAFY_CLIENT_ID,
                "client_secret": SSAFY_CLIENT_SECRET,
                "redirect_uri": SSAFY_REDIRECT_URI,
                "code": code,
            },
            headers={"Content-Type": "application/x-www-form-urlencoded;charset=utf-8"},
        )

        if token_res.status_code != 200:
            raise HTTPException(status_code=401, detail=f"Failed to get access token: {token_res.text}")

        try:
            token_json = token_res.json()
        except Exception:
            raise HTTPException(status_code=502, detail=f"Token response is not JSON: {token_res.text}")
        access_token = token_json.get("access_token")

        # userinfo 요청
        userinfo_res = await client.get(
            SSAFY_USERINFO_URL,
            headers={"Authorization": f"Bearer {access_token}"},
        )

        if userinfo_res.status_code != 200:
            raise HTTPException(status_code=401, detail=f"Failed to get user info: {userinfo_res.text}")

        try:
            userinfo = userinfo_res.json()
        except Exception:
            raise HTTPException(status_code=502, detail=f"Userinfo response is not JSON: {userinfo_res.text}")
        
        # userinfo에서 userId 추출
        user_id = userinfo.get("userId")
        if not user_id:
            raise HTTPException(status_code=400, detail="userId not found in userinfo")
        
        # SSO Open API에 사용자 정보 요청
        if not SSAFY_API_KEY:
            raise HTTPException(status_code=500, detail="API_KEY not configured")

        sso_user_api_url = f"{SSAFY_USER_API_BASE}/{user_id}?apiKey={SSAFY_API_KEY}"
        sso_user_res = await client.get(sso_user_api_url)
        
        if sso_user_res.status_code != 200:
            raise HTTPException(
                status_code=sso_user_res.status_code, 
                detail=f"Failed to get user from SSO API: {sso_user_res.text}"
            )
        
        try:
            sso_user_data = sso_user_res.json()
        except Exception:
            raise HTTPException(
                status_code=502, 
                detail=f"SSO API response is not JSON: {sso_user_res.text}"
            )

    # 데이터베이스에 User 저장/업데이트
    try:
        # userinfo와 sso_user_data에서 데이터 추출
        user_id = userinfo.get("userId")
        user_name = userinfo.get("name") or sso_user_data.get("name", "")
        user_email = userinfo.get("email") or sso_user_data.get("email", "")
        edu = sso_user_data.get("edu", "")
        ent_regn = sso_user_data.get("entRegn", "")
        clss = sso_user_data.get("clss", "")
        
        # User 조회 (userId 기준)
        db_user = await crud_auth.get_user_by_user_id(db, user_id)
        
        is_new_user = False
        if db_user:
            # User가 이미 존재하면 정보 업데이트
            db_user = await crud_auth.update_user(
                db, db_user, user_name, user_email, edu, ent_regn, clss
            )
            print(f"✅ 기존 사용자 로그인: {user_name}")
        else:
            # User가 없으면 새로 생성 (회원가입)
            is_new_user = True
            db_user = await crud_auth.create_user(
                db, user_id, user_name, user_email, edu, ent_regn, clss
            )
            print(f"🎉 새 사용자 회원가입: {user_name}")
        
        # JWT 토큰 생성
        settings = get_setting()
        access_token_expires = timedelta(hours=settings.JWT_ACCESS_TOKEN_EXPIRE_HOURS)
        access_token = create_access_token(
            data={"user_id": db_user.userId},
            expires_delta=access_token_expires
        )
        
        # Redis에 토큰 저장 (키: token:{user_id}, 값: 토큰, TTL: 토큰 만료 시간과 동일)
        redis_client = await get_redis_client()
        redis_key = db_user.userId
        await redis_client.setex(
            redis_key,
            int(access_token_expires.total_seconds()),
            access_token
        )
        print(f"✅ JWT 토큰 발행 및 Redis 저장 완료: {db_user.userId}")
        
        frontend_redirect_url = f"http://localhost:5173/auth/callback?token={access_token}"
        return RedirectResponse(url=frontend_redirect_url, status_code=302)
        
    except Exception as e:
        await db.rollback()
        print(f"❌ 데이터베이스 오류: {e}")
        raise HTTPException(status_code=500, detail=f"Database error: {str(e)}")


@router.post(
    "/logout",
    response_model=SuccessResponse[LogoutResponse],
    tags=["auths"]
)
@router.get(
    "/logout",
    response_model=SuccessResponse[LogoutResponse],
    tags=["auths"]
)
async def logout(
    current_user = Depends(get_current_user)
):
    """
    로그아웃 - Redis에서 토큰 제거
    """
    redis_client = await get_redis_client()
    redis_key = current_user.userId
    await redis_client.delete(redis_key)
    
    logout_response = LogoutResponse(message="로그아웃되었습니다.")
    return {"data": logout_response}


# 4️⃣ 유저 정보 확인 (보호된 엔드포인트)
@router.get(
    "/user_info",
    response_model=SuccessResponse[UserRead],
    tags=["auths"]
)
async def user_info(
    current_user = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session)
):
    """현재 로그인한 사용자 정보 조회"""
    user_data = UserRead(
        name=current_user.name,
        email=current_user.email
    )
    return {"data": user_data}