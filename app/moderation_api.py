"""Жалобы и модерация."""
from fastapi import APIRouter, Depends, HTTPException
from app.database import get_db, one, many
from app.auth_api import current_user, require_moderator
from app.validation import ReportInput, ReportDecision

router=APIRouter(prefix="/reports",tags=["Модерация"])
TARGETS={"thread":("threads","thread_id"),"comment":("comments","comment_id"),
         "artwork":("artworks","artwork_id"),"message":("chat_messages","message_id")}


@router.post("/",status_code=201,summary="Пожаловаться")
def report(data:ReportInput,user=Depends(current_user),db=Depends(get_db)):
    if data.kind=="user":
        target=one(db,"SELECT id AS author_id FROM users WHERE id=%s",(data.target_id,))
        column=None
    else:
        table,column=TARGETS[data.kind]
        target=one(db,f"SELECT author_id FROM {table} WHERE id=%s",(data.target_id,))
    if not target:
        raise HTTPException(404,"Цель жалобы не найдена")
    if target["author_id"]==user["id"]:
        raise HTTPException(400,"Нельзя жаловаться на себя")
    if column:
        row=one(db,f"INSERT INTO reports(reporter_id,reported_user_id,{column},reason) VALUES (%s,%s,%s,%s) RETURNING *",
            (user["id"],target["author_id"],data.target_id,data.reason))
    else:
        row=one(db,"INSERT INTO reports(reporter_id,reported_user_id,reason) VALUES (%s,%s,%s) RETURNING *",
            (user["id"],target["author_id"],data.reason))
    db.commit()
    return row


@router.get("/",summary="Список жалоб")
def list_reports(user=Depends(require_moderator),db=Depends(get_db)):
    return many(db,"SELECT * FROM reports ORDER BY id DESC LIMIT 200")


@router.put("/{report_id}",summary="Рассмотреть жалобу")
def decide(report_id:int,data:ReportDecision,user=Depends(require_moderator),db=Depends(get_db)):
    row=one(db,"UPDATE reports SET status=%s,reviewed_by=%s,reviewed_at=now() WHERE id=%s AND status='pending' RETURNING *",
        (data.status,user["id"],report_id))
    if not row:
        raise HTTPException(404,"Открытая жалоба не найдена")
    db.commit()
    return row
