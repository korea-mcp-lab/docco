from fastapi import FastAPI
from contextlib import asynccontextmanager
from starlette.middleware.cors import CORSMiddleware
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException as StarletteHTTPException
from sshtunnel import SSHTunnelForwarder

from app.api.v1.endpoints import auths, documents, teams, chats, docco, streaming, mattermost
from app.db.session import db_engine 
from app.db.base import Base        
from app.core import error_handlers

from app.core.config import settings
import asyncio
import httpx

tunnel = None

@asynccontextmanager
async def lifespan(app: FastAPI):
    global tunnel
    
    print("[STARTUP] SSH 터널 연결 중...")
    try:
        tunnel = SSHTunnelForwarder(
            (settings.SSH_HOST, settings.SSH_PORT),
            ssh_username=settings.SSH_USER,
            ssh_pkey=settings.SSH_KEY_PATH,
            remote_bind_address=(settings.RDS_ENDPOINT, settings.RDS_PORT),
            local_bind_address=(settings.LOCAL_BIND_HOST, settings.LOCAL_BIND_PORT)
        )
        
        loop = asyncio.get_running_loop()
        await loop.run_in_executor(None, tunnel.start) 
        
        print(f"[SSH] 터널 연결 완료 → {settings.LOCAL_BIND_HOST}:{settings.LOCAL_BIND_PORT}")
    except Exception as e:
        print(f"❌ [SSH] 터널 연결 실패: {e}")
        raise

    # DB 테이블 생성
    print("[STARTUP] 데이터베이스 테이블 생성 중...")
    async with db_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all) 
    print("[STARTUP] 데이터베이스 준비 완료.")

    # 🔶 Mattermost HTTP Client 초기화
    print("[STARTUP] Mattermost HTTP Client 초기화 중...")
    app.state.mattermost_http_client = httpx.AsyncClient(timeout=10.0)
    print("[STARTUP] Mattermost Client 준비 완료.")
    yield
    
    # --- ⬇️ 애플리케이션 종료(Shutdown) 로직 ⬇️ ---
    print("[SHUTDOWN] 데이터베이스 엔진 종료 중...")
    await db_engine.dispose()

    # 🔶 Mattermost client close
    print("[SHUTDOWN] Mattermost Client 종료 중...")
    await app.state.mattermost_http_client.aclose()
    print("[SHUTDOWN] Mattermost Client 종료 완료.")

    if tunnel and tunnel.is_active:
        print("[SHUTDOWN] SSH 터널 닫는 중...")
        tunnel.stop() 
        print("[SHUTDOWN] SSH 터널 닫기 완료.")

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

app.include_router(streaming.router, prefix="/stream")
app.include_router(auths.router, prefix="/auths")
app.include_router(teams.router, prefix="/teams")
app.include_router(chats.router, prefix="/chats")
app.include_router(docco.router, prefix="/docco")
app.include_router(documents.router, prefix="/docs")
app.include_router(mattermost.router, prefix="/mm")

app.add_middleware(
    CORSMiddleware, 
    allow_origins=[
        "http://localhost:8000",
        "http://localhost:5173",
        "http://127.0.0.1:8000",
        "https://k13a404.p.ssafy.io",
        "https://tripp-hectographic-disgustedly.ngrok-free.dev",
        "https://logogrammatic-untunable-francesco.ngrok-free.dev",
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



