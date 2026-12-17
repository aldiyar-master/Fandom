"""Запуск сайта: локальная конфигурация, PostgreSQL, обновление и браузер."""
import argparse
import getpass
import os
from pathlib import Path
import secrets
import threading
import time
import urllib.request
import webbrowser

from dotenv import load_dotenv, set_key
from psycopg import connect as pg_connect, sql, OperationalError, errors
from app.database import connect, one
from app.setup_db import setup
from app.account_security import hash_password

ROOT = Path(__file__).resolve().parent
ENV = ROOT / ".env"


def configure():
    if not ENV.exists():
        ENV.write_text((ROOT / ".env.example").read_text(encoding="utf-8"), encoding="utf-8")
    load_dotenv(ENV, override=False)
    if not os.getenv("DB_PASSWORD") or os.getenv("DB_PASSWORD") in ("PASSWORD", "YOUR_POSTGRES_PASSWORD"):
        print("Первый запуск. Введите настройки своего PostgreSQL. Enter — оставить значение.")
        for key, label, default in (("DB_HOST", "Хост", "localhost"), ("DB_PORT", "Порт", "5432"),
                                    ("DB_NAME", "Имя базы", "Fandom"), ("DB_USER", "Пользователь", "postgres")):
            current = os.getenv(key, default)
            value = input(f"{label} [{current}]: ").strip() or current
            os.environ[key] = value
            set_key(str(ENV), key, value)
        password = getpass.getpass("Пароль PostgreSQL: ")
        os.environ["DB_PASSWORD"] = password
        set_key(str(ENV), "DB_PASSWORD", password)
    key = os.getenv("JWT_SECRET", "")
    if len(key) < 32 or key.startswith("CHANGE_ME"):
        key = secrets.token_urlsafe(48)
        os.environ["JWT_SECRET"] = key
        set_key(str(ENV), "JWT_SECRET", key)


def ensure_database():
    name = os.getenv("DB_NAME", "Fandom")
    # Проверяем подключение и создаём только отсутствующую БД с согласия.
    try:
        with connect() as db:
            db.execute("SELECT 1")
        return
    except OperationalError:
        with pg_connect(host=os.getenv("DB_HOST", "localhost"), port=int(os.getenv("DB_PORT", "5432")),
                        dbname="postgres", user=os.getenv("DB_USER", "postgres"),
                        password=os.getenv("DB_PASSWORD", ""), connect_timeout=5, autocommit=True) as admin:
            if admin.execute("SELECT 1 FROM pg_database WHERE datname=%s", (name,)).fetchone():
                raise RuntimeError("База существует, но нет доступа. Проверьте права доступа.")
            if input(f"База {name} не существует. Создать её? [y/N]: ").lower().strip() not in ("y", "yes", "д", "да"):
                raise RuntimeError("Создание отменено. Укажите существующую БД в .env.")
            try:
                admin.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(name)))
            except errors.DuplicateDatabase:
                pass


def demo_setup():
    """Только изолированная учебная база; реальные аккаунты не затрагиваются."""
    if os.getenv("DB_NAME") != "fandom_demo" or os.getenv("FANDOM_DEMO") != "1":
        raise RuntimeError("Демо может использовать только fandom_demo.")
    accounts = []
    with connect() as db:
        # Маркер гарантирует, что чужая существующая БД с этим именем не изменится автоматически.
        if not one(db, "SELECT to_regclass('public.fandom_demo_marker') AS marker")["marker"]:
            raise RuntimeError("База fandom_demo не помечена как учебная. Используйте отдельную демо-базу.")
        for username, role in (("demo_member", "user"), ("demo_creator", "creator"),
                               ("demo_admin", "admin")):
            password = secrets.token_urlsafe(18)
            row = one(db, """INSERT INTO users(username,email,password_hash,role_id,email_verified,role_manually_set)
              VALUES (%s,%s,%s,(SELECT id FROM roles WHERE name=%s),TRUE,TRUE)
              ON CONFLICT(username) DO UPDATE SET password_hash=EXCLUDED.password_hash,
              role_id=EXCLUDED.role_id,email_verified=TRUE,is_banned=FALSE,role_manually_set=TRUE,token_version=users.token_version+1
              RETURNING id""", (username, username+"@example.invalid", hash_password(password), role))
            accounts.append((username, password, role, row["id"]))
        row = one(db, "SELECT id FROM fandoms WHERE lower(name)='minecraft'")
        if row:
            fid, member, creator = row["id"], accounts[0][3], accounts[1][3]
            db.execute("INSERT INTO fandom_members(user_id,fandom_id) VALUES (%s,%s),(%s,%s) ON CONFLICT DO NOTHING",
                       (member,fid,creator,fid))
            thread = one(db, "SELECT id FROM threads WHERE fandom_id=%s AND title=%s AND author_id=%s", (fid,"Какой ваш любимый биом?",member))
            if not thread:
                thread=one(db,"INSERT INTO threads(fandom_id,author_id,title,content) VALUES (%s,%s,%s,%s) RETURNING id",
                           (fid,member,"Какой ваш любимый биом?","Учебное обсуждение: расскажите о своём любимом месте в Minecraft."))
                db.execute("INSERT INTO comments(thread_id,author_id,content) VALUES (%s,%s,%s)",(thread["id"],creator,"Мне нравятся горы и пещеры!"))
                db.execute("INSERT INTO chat_messages(fandom_id,author_id,content) VALUES (%s,%s,%s)",(fid,creator,"Привет! Это учебный чат. Открой второе окно и попробуй отправить сообщение."))
    print("\nДЕМО: отдельная база fandom_demo, настоящая регистрация отключена.")
    print("Учебные аккаунты (пароли действуют до следующего запуска):")
    for username, password, role, _ in accounts:
        print(f"  {username:15} {password}  ({role})")
    print("Откройте два разных аккаунта в обычном и приватном окнах браузера.\n")


def prepare_demo():
    if os.getenv("DB_HOST", "localhost") not in ("localhost", "127.0.0.1", "::1"):
        raise RuntimeError("Демо-режим разрешён только на локальном PostgreSQL.")
    os.environ["DB_NAME"] = "fandom_demo"
    os.environ["FANDOM_DEMO"] = "1"
    # Отдельный JWT-секрет исключает пересечение токенов реальной и демо-БД.
    os.environ["JWT_SECRET"] = secrets.token_urlsafe(48)
    with pg_connect(host=os.getenv("DB_HOST", "localhost"), port=int(os.getenv("DB_PORT", "5432")),
                    dbname="postgres", user=os.getenv("DB_USER", "postgres"),
                    password=os.getenv("DB_PASSWORD", ""), connect_timeout=5, autocommit=True) as admin:
        exists=admin.execute("SELECT 1 FROM pg_database WHERE datname='fandom_demo'").fetchone()
        if not exists:
            admin.execute("CREATE DATABASE fandom_demo")
            with connect() as db:
                db.execute("CREATE TABLE fandom_demo_marker (id INT PRIMARY KEY)")
        else:
            with connect() as db:
                if not one(db, "SELECT to_regclass('public.fandom_demo_marker') AS marker")["marker"]:
                    raise RuntimeError("Существующая fandom_demo не помечена как учебная; она не изменена.")


def open_when_ready(url):
    for _ in range(50):
        try:
            with urllib.request.urlopen(url+"/health", timeout=1) as reply:
                if reply.status == 200:
                    webbrowser.open(url)
                    return
        except (OSError, ValueError):
            time.sleep(.2)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--demo", action="store_true")
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args()
    configure()
    if args.demo:
        prepare_demo()
    else:
        os.environ.pop("FANDOM_DEMO", None)
        if os.getenv("DB_NAME", "").lower() == "fandom_demo":
            raise RuntimeError("Для учебной базы используйте DEMO.bat; для START укажите рабочую БД в .env.")
        ensure_database()
    setup()
    if args.demo:
        demo_setup()
    url = "http://127.0.0.1:8000"
    print("Сайт:", url, "| API:", url+"/docs", "| Ctrl+C — остановить.")
    if not args.demo and not os.getenv("SMTP_HOST"):
        print("SMTP пока не настроен: каталог работает, для регистрации заполните .env.")
    if not args.no_browser:
        threading.Thread(target=open_when_ready, args=(url,), daemon=True).start()
    # Одна копия приложения: список WebSocket-соединений общий для процесса.
    import uvicorn
    uvicorn.run("app.main:app", host="127.0.0.1", port=8000, workers=1, ws_max_size=65536)


if __name__ == "__main__":
    try:
        main()
    except (OperationalError, RuntimeError, errors.InsufficientPrivilege) as exc:
        print("Не удалось запустить Fandom:", exc)
        print("Убедитесь, что PostgreSQL запущен, и проверьте DB_HOST, DB_PORT, DB_NAME, DB_USER, DB_PASSWORD в .env.")
        raise SystemExit(1)
