from fastapi import APIRouter, Request, HTTPException
from fastapi.responses import RedirectResponse, JSONResponse
from urllib.parse import urlencode
import httpx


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
async def callback(request: Request):
    code = request.query_params.get("code")
    print(code)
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
        print("access_token:", access_token)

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

    # ⚙️ 이 시점에서 userinfo를 세션/쿠키에 저장하거나, 그대로 프론트로 전달
    # “회원 관리하지 않겠다”면 userinfo만 그대로 리턴 가능
    return JSONResponse(content={"user": userinfo, "token": token_json})


@router.post("/logout")
def logout():
    return {"logout" : "pass"}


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