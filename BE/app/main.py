from fastapi import FastAPI
from contextlib import asynccontextmanager
from starlette.middleware.cors import CORSMiddleware

from app.api.v1.endpoints import auths
from app.db.session import db_engine 
from app.db.base import Base        

@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    애플리케이션 시작/종료 시 이벤트를 비동기로 처리합니다.
    """
    print("🚀 애플리케이션 시작...")
    
    async with db_engine.begin() as conn:
        print("DB 테이블 생성 시도...")
        await conn.run_sync(Base.metadata.create_all) 
        print("DB 테이블 생성 완료.")
    
    yield
    
    print("DB 엔진 연결 풀 해제...")
    await db_engine.dispose()
    print("애플리케이션 종료.")

app = FastAPI(
    title="My Project API",
    description="비동기 FastAPI + SQLAlchemy",
    lifespan=lifespan
)

app = FastAPI(root_path="/api/v1")
app.include_router(auths.router, prefix="/auths")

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

