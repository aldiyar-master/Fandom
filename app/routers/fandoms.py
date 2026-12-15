from functools import reduce
from fastapi import APIRouter, Depends, HTTPException, Response, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.repositories import fandom as repo
from app.schemas.fandom import FandomCreate, FandomUpdate, FandomRead
from app.services import fandom as service
from app.storage import export_csv, load_csv
from app.routers.auth import require_admin

router = APIRouter(prefix="/fandoms", tags=["Fandoms"])


@router.get("/", response_model=list[FandomRead])
def get_fandoms(db: Session = Depends(get_db)):
    return repo.all_fandoms(db)


@router.get("/search", response_model=list[FandomRead])
def search_fandom(name: str, db: Session = Depends(get_db)):
    return repo.search(db, name)


@router.get("/categories")
def get_categories(db: Session = Depends(get_db)):
    return sorted({f.category for f in repo.all_fandoms(db)})


@router.post("/", response_model=FandomRead, status_code=201, dependencies=[Depends(require_admin)])
def create_fandom(data: FandomCreate, db: Session = Depends(get_db)):
    return service.create(db, data)


@router.get("/names")
def get_fandom_names(db: Session = Depends(get_db)):
    return list(map(lambda f: f.name, repo.all_fandoms(db)))


@router.get("/popular", response_model=list[FandomRead])
def get_popular_fandoms(min_members: int = Query(100, ge=0),
                        db: Session = Depends(get_db)):
    return list(filter(lambda f: f.members >= min_members, repo.all_fandoms(db)))


@router.get("/statistics")
def get_fandom_statistics(db: Session = Depends(get_db)):
    fandoms = repo.all_fandoms(db)
    total = reduce(lambda count, f: count + f.members, fandoms, 0)
    return {"total_fandoms": len(fandoms), "total_members": total,
            "average_members": round(total / len(fandoms), 2) if fandoms else 0}


@router.get("/export/json", response_model=list[FandomRead])
def export_fandoms_json(db: Session = Depends(get_db)):
    return repo.all_fandoms(db)


@router.post("/export/csv", dependencies=[Depends(require_admin)])
def export_fandoms_csv(db: Session = Depends(get_db)):
    data = [FandomRead.model_validate(f).model_dump() for f in repo.all_fandoms(db)]
    export_csv(data)
    return {"message": "CSV export successful", "exported": len(data)}


@router.post("/import/csv", dependencies=[Depends(require_admin)])
def import_fandoms_csv(db: Session = Depends(get_db)):
    try:
        records = [FandomCreate.model_validate(row) for row in load_csv()]
    except (ValueError, KeyError, TypeError, OSError) as error:
        raise HTTPException(400, "Invalid CSV data") from error
    return {"message": "CSV import completed", **service.import_records(db, records)}


@router.post("/import/json", dependencies=[Depends(require_admin)])
def import_fandoms_json(records: list[FandomCreate], db: Session = Depends(get_db)):
    return {"message": "JSON import completed", **service.import_records(db, records)}


@router.get("/{fandom_id}", response_model=FandomRead)
def get_fandom(fandom_id: int, db: Session = Depends(get_db)):
    return service.get_one(db, fandom_id)


@router.put("/{fandom_id}", response_model=FandomRead, dependencies=[Depends(require_admin)])
def update_fandom(fandom_id: int, data: FandomUpdate,
                  db: Session = Depends(get_db)):
    return service.update(db, fandom_id, data)


@router.delete("/{fandom_id}", status_code=204, response_class=Response, dependencies=[Depends(require_admin)])
def delete_fandom(fandom_id: int, db: Session = Depends(get_db)):
    service.delete(db, fandom_id)
    return Response(status_code=204)
