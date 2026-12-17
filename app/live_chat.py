"""WebSocket-комнаты: история в PostgreSQL, рассылка только внутри фандома."""
import asyncio
import logging
from urllib.parse import urlsplit

from fastapi import APIRouter, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.concurrency import run_in_threadpool
from fastapi.encoders import jsonable_encoder
from pydantic import ValidationError
from app.database import connect, one
from app.account_security import token_user
from app.fandom_api import fandom
from app.validation import MessageInput

router = APIRouter()
rooms = {}


class Peer:
    def __init__(self, socket):
        self.socket = socket
        self.lock = asyncio.Lock()

    async def send(self, event):
        async with self.lock:
            await asyncio.wait_for(self.socket.send_json(jsonable_encoder(event)), timeout=3)


def leave(room, peer):
    if room in rooms:
        rooms[room].discard(peer)
        if not rooms[room]:
            rooms.pop(room, None)


async def publish(room, message):
    peers = list(rooms.get(room, ()))
    results = await asyncio.gather(
        *(peer.send({"type": "message", "message": message}) for peer in peers),
        return_exceptions=True,
    )
    for peer, result in zip(peers, results):
        if isinstance(result, Exception):
            leave(room, peer)


def save_message(db, room, user, content):
    fandom(db, room)
    row = one(db, """INSERT INTO chat_messages(fandom_id,author_id,content)
        VALUES (%s,%s,%s) RETURNING id,fandom_id,author_id,content,created_at""",
        (room, user["id"], content))
    db.commit()
    return row | {"author": user["username"], "artwork_image": None}


def check_room(room):
    with connect() as db:
        fandom(db, room)


def save_socket_message(room, token, content):
    with connect() as db:
        user = token_user(db, token, lock=True)
        return save_message(db, room, user, content)


@router.websocket("/ws/chat/{fandom_id}")
async def socket_chat(socket: WebSocket, fandom_id: int):
    # Web-браузер должен подключаться с этого же сайта.
    origin = socket.headers.get("origin")
    if origin and urlsplit(origin).netloc != socket.headers.get("host"):
        await socket.close(code=1008)
        return
    try:
        await run_in_threadpool(check_room, fandom_id)
    except HTTPException:
        await socket.close(code=1008)
        return
    await socket.accept()
    peer = Peer(socket)
    rooms.setdefault(fandom_id, set()).add(peer)
    try:
        await peer.send({"type": "ready"})
        while True:
            raw = await socket.receive_text()
            if len(raw) > 20000:
                await socket.close(code=1009)
                break
            import json
            try:
                event = json.loads(raw)
                if not isinstance(event, dict):
                    raise ValueError()
                if event.get("type") == "ping":
                    await peer.send({"type": "pong"})
                    continue
                if event.get("type") != "message" or not isinstance(event.get("token"), str):
                    raise ValueError()
                data = MessageInput(content=event.get("content"))
                row = await run_in_threadpool(save_socket_message, fandom_id, event["token"], data.content)
                await publish(fandom_id, row)
            except (ValidationError, ValueError):
                await peer.send({"type": "error", "detail": "Неверный формат сообщения"})
            except HTTPException as exc:
                await peer.send({"type": "error", "detail": exc.detail})
    except (WebSocketDisconnect, RuntimeError, asyncio.TimeoutError):
        pass
    except Exception:
        logging.getLogger("fandom").exception("WebSocket error")
        try:
            await socket.close(code=1011)
        except Exception:
            pass
    finally:
        leave(fandom_id, peer)
