from fastapi import FastAPI
from contextlib import asynccontextmanager
from starlette.middleware.cors import CORSMiddleware
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.api.v1.endpoints import auths, teams, chats, docco
from app.db.session import db_engine 
from app.db.base import Base        
from app.core import error_handlers

@asynccontextmanager
async def lifespan(app: FastAPI):    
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

app.add_middleware(
    CORSMiddleware, 
    allow_origins=[
        "http://localhost:8000",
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

