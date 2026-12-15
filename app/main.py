from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from app.services.fandom import FandomNotFound, FandomConflict
from app.routers import fandoms, auth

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
app.include_router(auth.router)



@app.exception_handler(FandomNotFound)
async def not_found_handler(request: Request, error: FandomNotFound):
    return JSONResponse(status_code=404, content={"detail": str(error)})


@app.exception_handler(FandomConflict)
async def conflict_handler(request: Request, error: FandomConflict):
    return JSONResponse(status_code=409, content={"detail": str(error)})
