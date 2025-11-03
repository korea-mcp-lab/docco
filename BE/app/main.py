from fastapi import FastAPI
from .db.session import db_engine  
from .db.base import Base

def create_tables():
    Base.metadata.create_all(bind=db_engine)
    
def get_application():
    app = FastAPI()
    create_tables()
    return app

app = get_application()