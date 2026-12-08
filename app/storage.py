
import json
import csv

from pathlib import Path


DATA_DIR = Path(__file__).resolve().parent / "data"

JSON_FILE = DATA_DIR / "fandoms.json"
CSV_FILE = DATA_DIR / "fandoms.csv"



def load_fandoms():
    with open(JSON_FILE, "r", encoding="utf-8") as file:
        return json.load(file)



def save_fandoms(fandoms):
    with open(JSON_FILE, "w", encoding="utf-8") as file:
        json.dump(
            fandoms,
            file,
            ensure_ascii=False,
            indent=4
        )



def export_csv(fandoms):
    with open(
        CSV_FILE,
        "w",
        encoding="utf-8",
        newline=""
    ) as file:

        writer = csv.DictWriter(
            file,
            fieldnames=[
                "id",
                "name",
                "category",
                "members"
            ]
        )

        writer.writeheader()
        writer.writerows(fandoms)



def load_csv():
    with open(
        CSV_FILE,
        "r",
        encoding="utf-8",
        newline=""
    ) as file:

        reader = csv.DictReader(file)

        fandoms = []

        for row in reader:
            fandoms.append({
                "id": int(row["id"]),
                "name": row["name"],
                "category": row["category"],
                "members": int(row["members"])
            })

        return fandoms
