import httpx
from fastapi import FastAPI
from contextlib import asynccontextmanager
from starlette.middleware.cors import CORSMiddleware
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException as StarletteHTTPException
from sshtunnel import SSHTunnelForwarder

from app.api.v1.endpoints import auths, teams, chats, docco, mattermost
from app.db.session import db_engine 
from app.db.base import Base
from app.core import error_handlers

from app.core.config import get_setting


settings = get_setting()
tunnel = None  # 전역 SSH 터널 변수

@asynccontextmanager
async def lifespan(app: FastAPI):
    global tunnel

    print("[STARTUP] SSH 터널 연결 중...")
    tunnel = SSHTunnelForwarder(
        (settings.SSH_HOST, settings.SSH_PORT),
        ssh_username=settings.SSH_USER,
        ssh_pkey=settings.SSH_KEY_PATH,
        remote_bind_address=(settings.RDS_ENDPOINT, settings.RDS_PORT),
        local_bind_address=(settings.LOCAL_BIND_HOST, settings.LOCAL_BIND_PORT)
    )
    tunnel.start()
    print(f"[SSH] 터널 연결 완료 → {settings.LOCAL_BIND_HOST}:{settings.LOCAL_BIND_PORT}")

    app.state.mattermost_http_client = httpx.AsyncClient(
        base_url=settings.MATTERMOST_API_URL,
        timeout=10.0
    )
    print(f"[STARTUP] Mattermost 클라이언트 풀 생성 완료: {settings.MATTERMOST_API_URL}")

    async with db_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all) 
    
    yield
    
    await db_engine.dispose()

app = FastAPI(
    root_path="/api/v1",
    lifespan=lifespan
)

app.add_exception_handler(
    RequestValidationError, 
    error_handlers.validation_exception_handler
)
app.add_exception_handler(
    StarletteHTTPException, 
    error_handlers.http_exception_handler
)
app.add_exception_handler(
    Exception, 
    error_handlers.generic_exception_handler
)

app.include_router(auths.router, prefix="/auths")
app.include_router(teams.router, prefix="/teams")
app.include_router(chats.router, prefix="/chats")
app.include_router(docco.router, prefix="/docco")
app.include_router(mattermost.router, prefix="/mm")

app.add_middleware(
    CORSMiddleware, 
    allow_origins=[
        "http://localhost:8000",
        "http://localhost:5173",
        "http://127.0.0.1:8000",
        "https://k13a404.p.ssafy.io",
        "https://tripp-hectographic-disgustedly.ngrok-free.dev",
        "https://tripp-hectographic-disgustedly.ngrok-free.dev/docs#/auths/login_auths_login_get"
        "https://project.ssafy.com/oauth/sso-check",
    ],     
    allow_credentials=True,  
    allow_methods=["*"],
    allow_headers=["*"]
)

@app.get("/")
def greeting():
    return {"Hello" : "DocCo"}

@app.get("/health")
def health():
    return {"Health": "DocCo"}

