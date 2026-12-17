"""Загрузка и повторное кодирование изображений; доступ только творцам и админам."""
import os
from io import BytesIO
from pathlib import Path
from uuid import uuid4
from PIL import Image, ImageOps, UnidentifiedImageError
from fastapi import APIRouter, Depends, File, Form, UploadFile, HTTPException
from app.database import ROOT, get_db, one, many
from app.auth_api import current_user, optional_user
from app.fandom_api import fandom

router=APIRouter(tags=["Творчество"])
UPLOADS=ROOT/"app"/"uploads"/("demo_artworks" if os.getenv("FANDOM_DEMO")=="1" else "artworks")
UPLOADS.mkdir(parents=True,exist_ok=True)
MAX_BYTES=5*1024*1024


def validate_image(raw):
    if not raw or len(raw)>MAX_BYTES:
        raise HTTPException(400,"Изображение должно быть не более 5 МБ")
    try:
        with Image.open(BytesIO(raw)) as im:
            if im.format not in ("JPEG","PNG","WEBP") or im.width*im.height>16_000_000:
                raise ValueError()
            im.load()
            im=ImageOps.exif_transpose(im)
            im.thumbnail((1800,1800))
            # Повторное кодирование удаляет метаданные и не сохраняет произвольные байты.
            bg=Image.new("RGB",im.size,"#151821")
            if "A" in im.mode or "transparency" in im.info:
                rgba=im.convert("RGBA")
                bg.paste(rgba,mask=rgba.getchannel("A"))
            else:
                bg=im.convert("RGB")
            out=BytesIO()
            bg.save(out,format="JPEG",quality=88,optimize=True)
            return out.getvalue()
    except (OSError,ValueError,UnidentifiedImageError,Image.DecompressionBombError):
        raise HTTPException(400,"Нужен настоящий JPG, PNG или WEBP до 16 Мп") from None


@router.get("/fandoms/{fandom_id}/artworks",summary="Галерея")
def artworks(fandom_id:int,user=Depends(optional_user),db=Depends(get_db)):
    fandom(db,fandom_id)
    return many(db,"""SELECT a.*,u.username AS author,
        (SELECT count(*) FROM likes l WHERE l.artwork_id=a.id) AS likes,
        EXISTS(SELECT 1 FROM likes l WHERE l.artwork_id=a.id AND l.user_id=%s) AS liked
        FROM artworks a JOIN users u ON u.id=a.author_id WHERE a.fandom_id=%s ORDER BY a.id DESC LIMIT 100""",
        (user["id"] if user else None,fandom_id))


@router.post("/fandoms/{fandom_id}/artworks",status_code=201,summary="Загрузить арт")
def upload(fandom_id:int,title:str=Form(min_length=1,max_length=150),
           description:str=Form(default="",max_length=2000),image:UploadFile=File(),
           user=Depends(current_user),db=Depends(get_db)):
    if user["role_name"] not in ("creator","admin"):
        raise HTTPException(403,"Загружать арты могут только творцы и администраторы")
    fandom(db,fandom_id)
    if not title.strip():
        raise HTTPException(422,"Введите название")
    raw=image.file.read(MAX_BYTES+1)
    encoded=validate_image(raw)
    filename=uuid4().hex+".jpg"
    path=UPLOADS/filename
    path.write_bytes(encoded)
    try:
        row=one(db,"INSERT INTO artworks(author_id,fandom_id,title,description,image_path) VALUES (%s,%s,%s,%s,%s) RETURNING *",
            (user["id"],fandom_id,title.strip(),description.strip(),"/uploads/artworks/"+filename))
        db.commit()
        return row
    except Exception:
        path.unlink(missing_ok=True)
        raise
