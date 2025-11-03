from fastapi import FastAPI

from app.api.v1.endpoints import auths
from app.db.session import db_engine 
from app.db.base import Base

def create_tables():
    Base.metadata.create_all(bind=db_engine)

def get_application():
    app = FastAPI()
    app.include_router(auths.router, prefix="/auths", tags=["Authentication"])
    create_tables()
    return app

app = get_application()
