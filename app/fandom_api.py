"""Каталог фандомов, поиск, CRUD, CSV/JSON — без ORM."""
from functools import reduce
from fastapi import APIRouter, Depends, HTTPException, Query, Response
from app.database import get_db, one, many
from app.auth_api import require_admin, current_user
from app.validation import FandomInput, FandomImport
from app.storage import export_csv, load_csv

router = APIRouter(prefix="/fandoms", tags=["Фандомы"])
FIELDS = "id,name,category,members,description,image_path,image_source"


def all_fandoms(db):
    return many(db, "SELECT "+FIELDS+", (SELECT count(*) FROM fandom_members fm WHERE fm.fandom_id=f.id) AS joined_members FROM fandoms f ORDER BY id")


def fandom(db, fandom_id):
    row=one(db,"SELECT "+FIELDS+", (SELECT count(*) FROM fandom_members WHERE fandom_id=f.id) AS joined_members FROM fandoms f WHERE id=%s",(fandom_id,))
    if not row:
        raise HTTPException(404,"Фандом не найден")
    return row


def add_fandom(db,data):
    return one(db,"""INSERT INTO fandoms(name,category,members,description) VALUES (%s,%s,%s,%s)
        ON CONFLICT DO NOTHING RETURNING """+FIELDS, (data.name,data.category,data.members,data.description))


def import_records(db,records):
    added=0
    for data in records:
        if add_fandom(db,data):
            added+=1
    db.commit()
    return {"added":added,"skipped":len(records)-added}


@router.get("/", summary="Все фандомы")
def list_fandoms(db=Depends(get_db)):
    return all_fandoms(db)


@router.get("/search", summary="Поиск")
def search(name:str="",db=Depends(get_db)):
    # strpos ищет буквальную подстроку, а не SQL-шаблон.
    return many(db,"SELECT "+FIELDS+" FROM fandoms WHERE strpos(lower(name),lower(%s))>0 OR %s='' ORDER BY id",(name.strip(),name.strip()))


@router.get("/categories", summary="Категории")
def categories(db=Depends(get_db)):
    return sorted({f["category"] for f in all_fandoms(db)})


@router.get("/names", summary="Названия")
def names(db=Depends(get_db)):
    return list(map(lambda f:f["name"],all_fandoms(db)))


@router.get("/popular", summary="Популярные")
def popular(min_members:int=Query(100,ge=0),db=Depends(get_db)):
    return list(filter(lambda f:f["members"]>=min_members,all_fandoms(db)))


@router.get("/statistics", summary="Статистика")
def statistics(db=Depends(get_db)):
    rows=all_fandoms(db)
    total=reduce(lambda n,f:n+f["members"],rows,0)
    return {"total_fandoms":len(rows),"total_members":total,
            "average_members":round(total/len(rows),2) if rows else 0,
            "actual_memberships":sum(f["joined_members"] for f in rows)}


@router.get("/export/json", summary="Экспорт JSON")
def json_export(db=Depends(get_db)):
    return all_fandoms(db)


@router.post("/export/csv", summary="Экспорт CSV",dependencies=[Depends(require_admin)])
def csv_export(db=Depends(get_db)):
    rows=all_fandoms(db)
    export_csv(rows)
    return {"exported":len(rows),"message":"Файл app/data/fandoms.csv сохранён"}


@router.post("/import/csv", summary="Импорт CSV",dependencies=[Depends(require_admin)])
def csv_import(db=Depends(get_db)):
    try:
        records=[FandomInput.model_validate(r) for r in load_csv()]
    except (ValueError,KeyError,TypeError,OSError):
        raise HTTPException(400,"Некорректный CSV")
    return import_records(db,records)


@router.post("/import/json", summary="Импорт JSON",dependencies=[Depends(require_admin)])
def json_import(data:list[FandomImport],db=Depends(get_db)):
    return import_records(db,data)


@router.post("/", status_code=201, summary="Создать фандом",dependencies=[Depends(require_admin)])
def create(data:FandomInput,db=Depends(get_db)):
    row=add_fandom(db,data)
    if not row:
        raise HTTPException(409,"Фандом уже существует")
    db.commit()
    return row


@router.get("/{fandom_id}", summary="Один фандом")
def detail(fandom_id:int,db=Depends(get_db)):
    return fandom(db,fandom_id)


@router.put("/{fandom_id}", summary="Изменить фандом",dependencies=[Depends(require_admin)])
def update(fandom_id:int,data:FandomInput,db=Depends(get_db)):
    fandom(db,fandom_id)
    if one(db,"SELECT id FROM fandoms WHERE lower(name)=lower(%s) AND id<>%s",(data.name,fandom_id)):
        raise HTTPException(409,"Фандом уже существует")
    row=one(db,"UPDATE fandoms SET name=%s,category=%s,members=%s,description=%s WHERE id=%s RETURNING "+FIELDS,
            (data.name,data.category,data.members,data.description,fandom_id))
    db.commit()
    return row


@router.delete("/{fandom_id}", status_code=204, response_class=Response,summary="Удалить фандом",dependencies=[Depends(require_admin)])
def delete(fandom_id:int,db=Depends(get_db)):
    fandom(db,fandom_id)
    db.execute("DELETE FROM fandoms WHERE id=%s",(fandom_id,))
    db.commit()
    return Response(status_code=204)


@router.get("/{fandom_id}/membership",summary="Моё участие")
def membership(fandom_id:int,user=Depends(current_user),db=Depends(get_db)):
    fandom(db,fandom_id)
    return {"joined":bool(one(db,"SELECT 1 FROM fandom_members WHERE fandom_id=%s AND user_id=%s",(fandom_id,user["id"])))}


@router.post("/{fandom_id}/join",summary="Вступить")
def join(fandom_id:int,user=Depends(current_user),db=Depends(get_db)):
    fandom(db,fandom_id)
    db.execute("INSERT INTO fandom_members(fandom_id,user_id) VALUES (%s,%s) ON CONFLICT DO NOTHING",(fandom_id,user["id"]))
    db.commit()
    return {"joined":True}


@router.delete("/{fandom_id}/join",summary="Покинуть")
def leave(fandom_id:int,user=Depends(current_user),db=Depends(get_db)):
    db.execute("DELETE FROM fandom_members WHERE fandom_id=%s AND user_id=%s",(fandom_id,user["id"]))
    db.commit()
    return {"joined":False}
