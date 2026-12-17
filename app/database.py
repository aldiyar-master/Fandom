"""Подключение к PostgreSQL. Все запросы — обычный SQL и параметры %s."""
import os
from pathlib import Path
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")


def connect():
    import psycopg
    from psycopg.rows import dict_row
    return psycopg.connect(
        host=os.getenv("DB_HOST", "localhost"),
        port=int(os.getenv("DB_PORT", "5432")),
        dbname=os.getenv("DB_NAME", "Fandom"),
        user=os.getenv("DB_USER", "postgres"),
        password=os.getenv("DB_PASSWORD", ""),
        connect_timeout=5, row_factory=dict_row,
    )


def get_db():
    with connect() as db:
        yield db


def one(db, query, params=()):
    return db.execute(query, params).fetchone()


def many(db, query, params=()):
    return db.execute(query, params).fetchall()


if __name__ == "__main__":
    with connect() as db:
        print(one(db, "SELECT current_database() AS database, current_user AS username"))
