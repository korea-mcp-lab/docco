from fastapi import FastAPI
from contextlib import asynccontextmanager
from starlette.middleware.cors import CORSMiddleware
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException as StarletteHTTPException
from sshtunnel import SSHTunnelForwarder

from app.api.v1.endpoints import auths, teams, chats
from app.db.session import db_engine 
from app.db.base import Base        
from app.core import error_handlers

from app.core.config import get_setting

from BE.app.core.ssh_connection import LOCAL_BIND_HOST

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
        local_bind_address=(LOCAL_BIND_HOST, settings.LOCAL_BIND_PORT)
    )
    tunnel.start()
    print(f"[SSH] 터널 연결 완료 → {LOCAL_BIND_HOST}:{settings.LOCAL_BIND_PORT}")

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

app.add_middleware(
    CORSMiddleware, 
    allow_origins=["*"],     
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

