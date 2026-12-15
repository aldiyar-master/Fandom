from sqlalchemy import select
from sqlalchemy.orm import Session
from app.models import User, Role


def find_by_username(db: Session, username: str):
    return db.scalar(select(User).where(User.username == username))


def find_by_email(db: Session, email: str):
    return db.scalar(select(User).where(User.email == email))


def find_role(db: Session, name: str):
    return db.scalar(select(Role).where(Role.name == name))


def find_by_id(db: Session, user_id: int, lock: bool = False):
    query = select(User).where(User.id == user_id)
    if lock:
        query = query.with_for_update().execution_options(populate_existing=True)
    return db.scalar(query)


def add(db: Session, data: dict):
    user = User(**data)
    db.add(user)
    return user
