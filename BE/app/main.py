from fastapi import FastAPI
from api.v1.endpoints import auths


app = FastAPI(root_path="/api/v1")
app.include_router(auths.router, prefix="/auths")


@app.get("/")
def greeting():
    return {"Hello" : "DocCo"}

@app.get("/health")
def health():
    return {"Health": "DocCo"}