"""Самостоятельный пример этапов 1–4, не требует сервера или БД."""
import csv
import json
from functools import reduce
from pathlib import Path

source = Path(__file__).resolve().parents[1] / "app" / "data" / "fandoms.json"
fandoms = json.loads(source.read_text(encoding="utf-8"))  # список словарей


def show():
    for item in fandoms:  # цикл
        print(item["name"], "-", item["category"], "-", item["members"])


def search(query):
    return [item for item in fandoms if query.lower() in item["name"].lower()]


def statistics():
    names = list(map(lambda item: item["name"], fandoms))
    popular = list(filter(lambda item: item["members"] >= 100, fandoms))
    total = reduce(lambda count, item: count + item["members"], fandoms, 0)
    categories = {item["category"] for item in fandoms}
    return {"names": names, "popular": popular, "total": total, "categories": sorted(categories)}


def csv_example():
    with source.with_suffix(".csv").open(encoding="utf-8-sig", newline="") as file:
        return list(csv.DictReader(file))


if __name__ == "__main__":
    show()
    query = input("Поиск фандома: ").strip()
    matches = search(query)
    if matches:
        print(matches)
    else:
        print("Ничего не найдено")
    print(statistics())
    print("Строк в CSV:", len(csv_example()))
