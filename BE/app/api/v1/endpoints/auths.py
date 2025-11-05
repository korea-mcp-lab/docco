from fastapi import APIRouter, Depends, Request, HTTPException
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


router = APIRouter(
    tags=["auths"],
    responses={404: {"description": "Not found"}}
)


CLIENT_ID = "b4b8ad3b-3e30-4ea3-9ad8-68d7997e23b4"
CLIENT_SECRET = "d93af774-561e-4421-a001-63bcf3ca9430"  # 발급받은 비밀키
# ngrok 환경에서만 사용하는 리다이렉트 주소. ....free.dev 앞까지 전부 바꿔야함. (박심인)
REDIRECT_URI = "https://tripp-hectographic-disgustedly.ngrok-free.dev/auths/login/callback"
TOKEN_URL = "https://project.ssafy.com/ssafy/oauth2/token"
USERINFO_URL = "https://project.ssafy.com/ssafy/resources/userInfo"
AUTH_URL = "https://project.ssafy.com/oauth/sso-check"
SSO_USER_API_BASE = "https://project.ssafy.com/ssafy/open-api/v1/users"
API_KEY = "TOQCTOAODSJWYPMDMTRWBJIXYVAYWSFK"


@router.get("/login")
def login():
    params = {
        "client_id": CLIENT_ID,
        "redirect_uri": REDIRECT_URI,
        "response_type": "code",
    }
    url = f"{AUTH_URL}?{urlencode(params)}"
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
            TOKEN_URL,
            data={
                "grant_type": "authorization_code",
                "client_id": CLIENT_ID,
                "client_secret": CLIENT_SECRET,
                "redirect_uri": REDIRECT_URI,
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
            USERINFO_URL,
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
        if not API_KEY:
            raise HTTPException(status_code=500, detail="API_KEY not configured")
        
        sso_user_api_url = f"{SSO_USER_API_BASE}/{user_id}?apiKey={API_KEY}"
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
        redis_client = get_redis_client()
        redis_key = db_user.userId
        redis_client.setex(
            redis_key,
            int(access_token_expires.total_seconds()),
            access_token
        )
        print(f"✅ JWT 토큰 발행 및 Redis 저장 완료: {db_user.userId}")
        
        # 쿠키에 JWT 토큰 저장
        response = JSONResponse(content={
            "message": "회원가입 성공" if is_new_user else "로그인 성공",
            "user": {
                "userId": db_user.userId,
                "name": db_user.name,
                "email": db_user.email
            }
        })
        
        # HttpOnly 쿠키로 토큰 저장 (XSS 공격 방지)
        response.set_cookie(
            key="access_token",
            value=access_token,
            max_age=int(access_token_expires.total_seconds()),
            httponly=True,  # JavaScript에서 접근 불가 (XSS 방지)
            secure=settings.COOKIE_SECURE,  # HTTPS에서만 전송 (개발 환경에서는 False)
            samesite="lax"  # CSRF 방지
        )
        
        return response
        
    except Exception as e:
        await db.rollback()
        print(f"❌ 데이터베이스 오류: {e}")
        raise HTTPException(status_code=500, detail=f"Database error: {str(e)}")


@router.post("/logout")
@router.get("/logout")
async def logout(
    current_user = Depends(get_current_user)
):
    """
    로그아웃 - Redis에서 토큰 제거 및 쿠키 삭제
    """
    redis_client = get_redis_client()
    redis_key = current_user.userId
    redis_client.delete(redis_key)
    
    # 쿠키 삭제 (설정할 때와 동일한 옵션 필요)
    settings = get_setting()
    response = JSONResponse(content={"message": "로그아웃되었습니다."})
    response.delete_cookie(
        key="access_token",
        path="/",  # 쿠키 설정 시와 동일한 path
        secure=settings.COOKIE_SECURE,  # 쿠키 설정 시와 동일한 secure
        samesite="lax",  # 쿠키 설정 시와 동일한 samesite
        httponly=True  # 쿠키 설정 시와 동일한 httponly
    )
    
    return response


@router.get("/login/success")
def login_success():
    return {"login success" : "pass"}


# 4️⃣ 유저 정보 확인 (보호된 엔드포인트 예시)
@router.get("/user_info")
async def user_info(request: Request):
    auth_header = request.headers.get("Authorization")
    if not auth_header:
        raise HTTPException(status_code=401, detail="Missing Authorization header")

    token = auth_header.replace("Bearer ", "")
    async with httpx.AsyncClient() as client:
        res = await client.get(
            USERINFO_URL,
            headers={"Authorization": f"Bearer {token}"}
        )
        if res.status_code != 200:
            raise HTTPException(status_code=401, detail="Invalid token")
        return res.json()