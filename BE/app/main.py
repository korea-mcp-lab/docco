from fastapi import FastAPI

from app.api.v1.endpoints import auths
from app.db.session import db_engine 
from app.db.base import Base

from starlette.middleware.cors import CORSMiddleware

def create_tables():
    Base.metadata.create_all(bind=db_engine)


app = FastAPI()
app.include_router(auths.router, prefix="/auths", tags=["Authentication"])
app.add_middleware(
    CORSMiddleware, 
    allow_origins=["*"],
    # allow_credential=True,
    allow_methods=["*"],
    allow_headers=["*"]
)
create_tables()
