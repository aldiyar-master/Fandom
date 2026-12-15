from sqlalchemy import select, func
from sqlalchemy.orm import Session
from app.models import Fandom


def all_fandoms(db: Session):
    return list(db.scalars(select(Fandom).order_by(Fandom.id)))


def find_fandom(db: Session, fandom_id: int):
    return db.get(Fandom, fandom_id)


def find_by_name(db: Session, name: str):
    return db.scalar(select(Fandom).where(
        func.lower(Fandom.name) == name.lower()
    ))


def search(db: Session, name: str):
    return list(db.scalars(select(Fandom).where(
        Fandom.name.icontains(name.strip(), autoescape=True)
    ).order_by(Fandom.id)))


def add(db: Session, data: dict):
    fandom = Fandom(**data)
    db.add(fandom)
    return fandom


def remove(db: Session, fandom: Fandom):
    db.delete(fandom)
