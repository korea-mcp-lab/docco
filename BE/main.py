from fastapi import FastAPI

app = FastAPI()

@app.get("/")
def syncronize_notion():
    return {"Hello" : "Syncronize"}
