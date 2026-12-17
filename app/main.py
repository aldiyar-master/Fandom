from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
import os
from app.database import ROOT, connect
from app import auth_api, fandom_api, community_api, artwork_api, moderation_api, live_chat

app=FastAPI(title="Fandom API",version="1.8.0",description="Сообщества, аккаунты, обсуждения, творчество и чат в реальном времени.")
for module in (auth_api,fandom_api,community_api,artwork_api,moderation_api,live_chat):
    app.include_router(module.router)
app.mount("/static",StaticFiles(directory=ROOT/"app"/"static"),name="static")
app.mount("/uploads/artworks",StaticFiles(directory=artwork_api.UPLOADS),name="artworks")


@app.get("/health",summary="Проверка сервера",tags=["Сервер"])
def health():
    return {"status":"OK","service":"Fandom API","demo":os.getenv("FANDOM_DEMO")=="1"}


@app.get("/health/db", summary="Проверка PostgreSQL", tags=["Сервер"])
def health_db():
    with connect() as db:
        db.execute("SELECT 1")
    return {"status":"OK","database":"PostgreSQL"}


# Главная страница и URL интерфейса (отдельно от API).
@app.get("/",include_in_schema=False)
@app.get("/community/{fandom_id}",include_in_schema=False)
@app.get("/login",include_in_schema=False)
@app.get("/register",include_in_schema=False)
@app.get("/verify",include_in_schema=False)
@app.get("/profile",include_in_schema=False)
@app.get("/moderation",include_in_schema=False)
def site(request:Request,fandom_id:int|None=None):
    return FileResponse(ROOT/"app"/"templates"/"index.html")


@app.exception_handler(Exception)
async def unexpected_error(request:Request,exc:Exception):
    # Не раскрываем параметры подключения и SQL через ответы сервера.
    import logging
    logging.getLogger("fandom").exception("Ошибка сервера: %s",type(exc).__name__)
    return JSONResponse(status_code=500,content={"detail":"Ошибка сервера. Проверьте PostgreSQL, .env и запуск setup_db."})
