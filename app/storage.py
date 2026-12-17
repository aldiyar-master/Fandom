import csv
import json
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent / "data"
JSON_FILE = DATA_DIR / "fandoms.json"
CSV_FILE = DATA_DIR / "fandoms.csv"


def load_fandoms():
    return json.loads(JSON_FILE.read_text(encoding="utf-8"))


def save_fandoms(fandoms):
    JSON_FILE.write_text(json.dumps(fandoms, ensure_ascii=False, indent=4), encoding="utf-8")


def export_csv(fandoms):
    with CSV_FILE.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=["id","name","category","members","description"], extrasaction="ignore")
        writer.writeheader()
        writer.writerows(fandoms)


def load_csv():
    with CSV_FILE.open(encoding="utf-8", newline="") as file:
        return [{"name": r["name"], "category": r["category"], "members": int(r["members"]),
                 "description": r.get("description") or None} for r in csv.DictReader(file)]
