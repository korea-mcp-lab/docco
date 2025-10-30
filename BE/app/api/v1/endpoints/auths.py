from fastapi import APIRouter


router = APIRouter(
    tags=["auths"],
    responses={404: {"description": "Not found"}}
)


@router.get("/login")
def login():
    
    return {"login" : "pass"}


@router.post("/logout")
def logout():
    return {"logout" : "pass"}


@router.get("/user_info")
def user_info():
    return {"user_info" : "pass"}