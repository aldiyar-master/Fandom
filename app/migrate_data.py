
from sqlalchemy import func

from app.database import SessionLocal
from app.models import Fandom
from app.storage import load_fandoms


def migrate_fandoms():
    fandoms = load_fandoms()
    db = SessionLocal()

    added = 0
    skipped = 0

    try:
        for item in fandoms:
            name = item["name"].strip()

            existing = db.query(Fandom).filter(
                func.lower(Fandom.name) == name.lower()
            ).first()

            if existing:
                skipped += 1
                continue

            new_fandom = Fandom(
                name=name,
                category=item["category"],
                members=item["members"]
            )

            db.add(new_fandom)
            added += 1

        db.commit()

        print("Migration completed!")
        print("Added:", added)
        print("Skipped:", skipped)

    except Exception as error:
        db.rollback()
        print("Migration error:", error)

    finally:
        db.close()


if __name__ == "__main__":
    migrate_fandoms()
