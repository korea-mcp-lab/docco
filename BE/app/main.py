from fastapi import FastAPI
from starlette.middleware.cors import CORSMiddleware
from api.v1.endpoints import auths

app = FastAPI()

app.add_middleware(
    CORSMiddleware, 
    allow_origins=["*"],
    # allow_credential=True,
    allow_methods=["*"],
    allow_headers=["*"]
)

app.include_router(auths.router, prefix="/auths")


@app.get("/")
def greeting():
    return {"Hello" : "DocCo"}