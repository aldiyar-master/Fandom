from fastapi import FastAPI
from app.routers import fandoms

app = FastAPI(
    title="Fandom",
    description="Платформа для фан-сообществ",
    version="1.0.0"
)


@app.get("/")
async def home():
    return {
        "message": "Welcome to Fandom!",
        "project": "Fandom",
        "status": "Running"
    }


@app.get("/health")
async def health():
    return {
        "status": "OK",
        "service": "Fandom API"
    }


app.include_router(fandoms.router)