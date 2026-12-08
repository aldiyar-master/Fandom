
from fastapi import APIRouter, HTTPException, Depends
from functools import reduce
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError

from app.database import get_db
from app.models import Fandom
from app.storage import export_csv, load_csv


router = APIRouter(
    prefix="/fandoms",
    tags=["Fandoms"]
)


# Pydantic - валидация данных
class FandomCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    category: str = Field(
        default="Other",
        min_length=1,
        max_length=100
    )
    members: int = Field(default=0, ge=0)


# Преобразование объекта БД в словарь
def fandom_to_dict(fandom):
    return {
        "id": fandom.id,
        "name": fandom.name,
        "category": fandom.category,
        "members": fandom.members
    }


# GET - получение всех фандомов
@router.get("/")
def get_fandoms(db: Session = Depends(get_db)):
    fandoms = db.query(Fandom).order_by(Fandom.id).all()

    return [
        fandom_to_dict(fandom)
        for fandom in fandoms
    ]


# GET - поиск фандомов
@router.get("/search")
def search_fandom(
    name: str,
    db: Session = Depends(get_db)
):
    fandoms = db.query(Fandom).filter(
        Fandom.name.ilike(f"%{name.strip()}%")
    ).all()

    return [
        fandom_to_dict(fandom)
        for fandom in fandoms
    ]


# GET - получение категорий
@router.get("/categories")
def get_categories(db: Session = Depends(get_db)):
    fandoms = db.query(Fandom).all()

    categories = {
        fandom.category
        for fandom in fandoms
    }

    return sorted(categories)


# POST - создание фандома
@router.post("/")
def create_fandom(
    fandom: FandomCreate,
    db: Session = Depends(get_db)
):
    name = fandom.name.strip()
    category = fandom.category.strip()

    if not name or not category:
        raise HTTPException(
            status_code=400,
            detail="Name and category cannot be empty"
        )

    existing = db.query(Fandom).filter(
        func.lower(Fandom.name) == name.lower()
    ).first()

    if existing:
        raise HTTPException(
            status_code=409,
            detail="This fandom already exists!"
        )

    new_fandom = Fandom(
        name=name,
        category=category,
        members=fandom.members
    )

    db.add(new_fandom)

    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Database constraint violation"
        )

    db.refresh(new_fandom)

    return fandom_to_dict(new_fandom)


# MAP - получение названий
@router.get("/names")
def get_fandom_names(db: Session = Depends(get_db)):
    fandoms = db.query(Fandom).all()

    return list(
        map(lambda fandom: fandom.name, fandoms)
    )


# FILTER - популярные фандомы
@router.get("/popular")
def get_popular_fandoms(
    min_members: int = 100,
    db: Session = Depends(get_db)
):
    fandoms = db.query(Fandom).all()

    popular = list(
        filter(
            lambda fandom: fandom.members >= min_members,
            fandoms
        )
    )

    return [
        fandom_to_dict(fandom)
        for fandom in popular
    ]


# REDUCE - статистика
@router.get("/statistics")
def get_fandom_statistics(
    db: Session = Depends(get_db)
):
    fandoms = db.query(Fandom).all()

    total_members = reduce(
        lambda total, fandom: total + fandom.members,
        fandoms,
        0
    )

    total_fandoms = len(fandoms)

    average_members = (
        round(total_members / total_fandoms, 2)
        if total_fandoms > 0
        else 0
    )

    return {
        "total_fandoms": total_fandoms,
        "total_members": total_members,
        "average_members": average_members
    }


# Экспорт JSON
@router.get("/export/json")
def export_fandoms_json(
    db: Session = Depends(get_db)
):
    fandoms = db.query(Fandom).all()

    return [
        fandom_to_dict(fandom)
        for fandom in fandoms
    ]


# Экспорт CSV
@router.post("/export/csv")
def export_fandoms_csv(
    db: Session = Depends(get_db)
):
    fandoms = db.query(Fandom).all()

    data = [
        fandom_to_dict(fandom)
        for fandom in fandoms
    ]

    export_csv(data)

    return {
        "message": "CSV export successful",
        "exported": len(data)
    }


# Общая функция импорта
def import_fandoms(items, db):
    existing_names = {
        fandom.name.strip().lower()
        for fandom in db.query(Fandom).all()
    }

    added = 0
    skipped = 0

    for item in items:
        name = item.name.strip()
        category = item.category.strip()

        if not name or not category:
            skipped += 1
            continue

        if name.lower() in existing_names:
            skipped += 1
            continue

        new_fandom = Fandom(
            name=name,
            category=category,
            members=item.members
        )

        db.add(new_fandom)

        existing_names.add(name.lower())
        added += 1

    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Database constraint violation"
        )

    return {
        "added": added,
        "skipped": skipped
    }


# Импорт CSV
@router.post("/import/csv")
def import_fandoms_csv(
    db: Session = Depends(get_db)
):
    try:
        items = [
            FandomCreate(**item)
            for item in load_csv()
        ]

    except (ValueError, KeyError, TypeError, OSError):
        raise HTTPException(
            status_code=400,
            detail="Invalid CSV data"
        )

    result = import_fandoms(items, db)

    return {
        "message": "CSV import completed",
        **result
    }


# Импорт JSON
@router.post("/import/json")
def import_fandoms_json(
    items: list[FandomCreate],
    db: Session = Depends(get_db)
):
    result = import_fandoms(items, db)

    return {
        "message": "JSON import completed",
        **result
    }
