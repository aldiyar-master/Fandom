"""Обсуждения, комментарии, лайки и чат через HTTP и WebSocket."""
from fastapi import APIRouter, Depends, HTTPException, Query
from app.database import get_db, one, many
from app.auth_api import current_user, optional_user
from app.validation import ThreadInput, MessageInput
from app.fandom_api import fandom
from app.live_chat import save_message, publish
from fastapi.concurrency import run_in_threadpool

router=APIRouter(tags=["Общение"])


def uid(user):
    return user["id"] if user else None


@router.get("/fandoms/{fandom_id}/threads",summary="Обсуждения")
def threads(fandom_id:int,user=Depends(optional_user),db=Depends(get_db)):
    fandom(db,fandom_id)
    return many(db,"""SELECT t.*,u.username AS author,
        (SELECT count(*) FROM comments c WHERE c.thread_id=t.id) AS comments,
        (SELECT count(*) FROM likes l WHERE l.thread_id=t.id) AS likes,
        EXISTS(SELECT 1 FROM likes l WHERE l.thread_id=t.id AND l.user_id=%s) AS liked
        FROM threads t JOIN users u ON u.id=t.author_id
        WHERE t.fandom_id=%s ORDER BY t.id DESC LIMIT 100""",(uid(user),fandom_id))


@router.post("/fandoms/{fandom_id}/threads",status_code=201,summary="Создать обсуждение")
def create_thread(fandom_id:int,data:ThreadInput,user=Depends(current_user),db=Depends(get_db)):
    fandom(db,fandom_id)
    row=one(db,"INSERT INTO threads(fandom_id,author_id,title,content) VALUES (%s,%s,%s,%s) RETURNING *",
        (fandom_id,user["id"],data.title,data.content))
    db.commit()
    return row


def require_thread(db,thread_id,lock=False):
    row=one(db,"SELECT * FROM threads WHERE id=%s"+(" FOR UPDATE" if lock else ""),(thread_id,))
    if not row:
        raise HTTPException(404,"Обсуждение не найдено")
    return row


@router.get("/threads/{thread_id}/comments",summary="Комментарии")
def comments(thread_id:int,user=Depends(optional_user),db=Depends(get_db)):
    require_thread(db,thread_id)
    return many(db,"""SELECT c.*,u.username AS author,
        (SELECT count(*) FROM likes l WHERE l.comment_id=c.id) AS likes,
        EXISTS(SELECT 1 FROM likes l WHERE l.comment_id=c.id AND l.user_id=%s) AS liked
        FROM comments c JOIN users u ON u.id=c.author_id WHERE c.thread_id=%s ORDER BY c.id LIMIT 200""",
        (uid(user),thread_id))


@router.post("/threads/{thread_id}/comments",status_code=201,summary="Написать комментарий")
def create_comment(thread_id:int,data:MessageInput,user=Depends(current_user),db=Depends(get_db)):
    if require_thread(db,thread_id,lock=True)["is_locked"]:
        raise HTTPException(403,"Обсуждение закрыто")
    row=one(db,"INSERT INTO comments(thread_id,author_id,content) VALUES (%s,%s,%s) RETURNING *",
        (thread_id,user["id"],data.content))
    db.commit()
    return row


# Таблицы и имена полей выбираются только из фиксированного словаря.
LIKE_TARGETS={"thread":("threads","thread_id"),"comment":("comments","comment_id"),"artwork":("artworks","artwork_id")}


def like_target(db,kind,target_id):
    if kind not in LIKE_TARGETS:
        raise HTTPException(400,"Неизвестный тип публикации")
    table,column=LIKE_TARGETS[kind]
    if not one(db,f"SELECT id FROM {table} WHERE id=%s",(target_id,)):
        raise HTTPException(404,"Публикация не найдена")
    return column


@router.post("/likes/{kind}/{target_id}",summary="Поставить лайк")
def like(kind:str,target_id:int,user=Depends(current_user),db=Depends(get_db)):
    column=like_target(db,kind,target_id)
    db.execute(f"INSERT INTO likes(user_id,{column}) VALUES (%s,%s) ON CONFLICT DO NOTHING",(user["id"],target_id))
    db.commit()
    return {"liked":True,"likes":one(db,f"SELECT count(*) AS n FROM likes WHERE {column}=%s",(target_id,))["n"]}


@router.delete("/likes/{kind}/{target_id}",summary="Убрать лайк")
def unlike(kind:str,target_id:int,user=Depends(current_user),db=Depends(get_db)):
    column=like_target(db,kind,target_id)
    db.execute(f"DELETE FROM likes WHERE user_id=%s AND {column}=%s",(user["id"],target_id))
    db.commit()
    return {"liked":False,"likes":one(db,f"SELECT count(*) AS n FROM likes WHERE {column}=%s",(target_id,))["n"]}


@router.get("/fandoms/{fandom_id}/chat",summary="Сообщения чата")
def chat(fandom_id:int,limit:int=Query(100,ge=1,le=200),db=Depends(get_db)):
    fandom(db,fandom_id)
    return many(db,"""SELECT * FROM (SELECT m.id,m.fandom_id,m.author_id,m.content,m.created_at,u.username AS author,
        a.image_path AS artwork_image FROM chat_messages m JOIN users u ON u.id=m.author_id
        LEFT JOIN artworks a ON a.id=m.artwork_id WHERE m.fandom_id=%s ORDER BY m.id DESC LIMIT %s) q ORDER BY id""",
        (fandom_id,limit))


@router.post("/fandoms/{fandom_id}/chat",status_code=201,summary="Отправить сообщение")
async def send(fandom_id:int,data:MessageInput,user=Depends(current_user),db=Depends(get_db)):
    row=await run_in_threadpool(save_message,db,fandom_id,user,data.content)
    await publish(fandom_id,row)
    return row
