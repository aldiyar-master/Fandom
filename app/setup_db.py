"""Создаёт или обновляет таблицы и каталог без удаления существующих записей."""
from app.database import ROOT, connect
from app.catalog_data import seed_rows
from app.storage import load_fandoms


def setup():
    # Скрипт содержит BEGIN/COMMIT; используем autocommit для этой операции.
    with connect() as db:
        db.autocommit = True
        db.execute((ROOT / "schema.sql").read_text(encoding="utf-8"), prepare=False)
    with connect() as db:
        for row in seed_rows(load_fandoms()):
            name = row["name"]
            description = row.get("description")
            image = row.get("image_path")
            source = row.get("source_url")
            db.execute("""INSERT INTO fandoms(name,category,members,description,image_path,image_source)
                VALUES (%s,%s,%s,%s,%s,%s) ON CONFLICT DO NOTHING""",
                (name,row["category"],row["members"],description,image,source))
            # У существующих фандомов меняются только обложка и её источник,
            # пустое описание дополняется. ID, участники и публикации сохранены.
            db.execute("""UPDATE fandoms SET description=COALESCE(NULLIF(description,''),%s),
                image_path=COALESCE(%s,image_path), image_source=COALESCE(%s,image_source)
                WHERE lower(name)=lower(%s)""",
                (description,image,source,name))
    print("Fandom: PostgreSQL готов, каталог обновлён, данные сохранены.")


if __name__ == "__main__":
    setup()
