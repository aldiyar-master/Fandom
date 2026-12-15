from app.database import SessionLocal
from app.schemas.fandom import FandomCreate
from app.services.fandom import import_records
from app.storage import load_fandoms


def migrate_fandoms():
    records = [FandomCreate.model_validate(row) for row in load_fandoms()]
    with SessionLocal() as db:
        result = import_records(db, records)
    print("Migration completed:", result)


if __name__ == "__main__":
    migrate_fandoms()
