from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from app.repositories import fandom as repo
from app.schemas.fandom import FandomCreate, FandomUpdate


class FandomNotFound(Exception):
    pass


class FandomConflict(Exception):
    pass


def commit(db: Session):
    try:
        db.commit()
    except IntegrityError as error:
        db.rollback()
        raise FandomConflict("Database constraint violation") from error


def get_one(db: Session, fandom_id: int):
    fandom = repo.find_fandom(db, fandom_id)
    if fandom is None:
        raise FandomNotFound("Fandom not found")
    return fandom


def create(db: Session, data: FandomCreate):
    if repo.find_by_name(db, data.name):
        raise FandomConflict("Fandom already exists")
    fandom = repo.add(db, data.model_dump())
    commit(db)
    db.refresh(fandom)
    return fandom


def update(db: Session, fandom_id: int, data: FandomUpdate):
    fandom = get_one(db, fandom_id)
    existing = repo.find_by_name(db, data.name)
    if existing is not None and existing.id != fandom_id:
        raise FandomConflict("Fandom already exists")
    for field, value in data.model_dump().items():
        setattr(fandom, field, value)
    commit(db)
    db.refresh(fandom)
    return fandom


def delete(db: Session, fandom_id: int):
    fandom = get_one(db, fandom_id)
    repo.remove(db, fandom)
    commit(db)


def import_records(db: Session, records: list[FandomCreate]):
    names = {f.name.lower() for f in repo.all_fandoms(db)}
    added = skipped = 0
    for record in records:
        if record.name.lower() in names:
            skipped += 1
            continue
        repo.add(db, record.model_dump())
        names.add(record.name.lower())
        added += 1
    commit(db)
    return {"added": added, "skipped": skipped}
