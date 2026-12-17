"""Постоянный каталог для первичного заполнения и обновления БД.

Источники обложек находятся в catalog_entries.json, чтобы пользователь мог
проверить исходный ресурс. Файлы фотографий/постеров — в static/images.
"""
import json
from pathlib import Path

ENTRIES = json.loads(Path(__file__).with_name("catalog_entries.json").read_text(encoding="utf-8"))
CATALOG = {entry["name"]:(entry["slug"],entry["description"]) for entry in ENTRIES}


def seed_rows(local_rows):
    # Оригинальные пользовательские JSON/CSV не перезаписываются в обновлении.
    # Каталог из архива всё равно импортируется, а дополнительные локальные
    # сообщества сохраняются. Для встроенных имён используем новые обложки.
    seen = set()
    for entry in ENTRIES:
        name = entry["name"].lower()
        seen.add(name)
        yield entry
    for entry in local_rows:
        if entry["name"].lower() not in seen:
            seen.add(entry["name"].lower())
            yield entry
