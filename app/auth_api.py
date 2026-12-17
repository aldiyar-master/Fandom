"""Регистрация, подтверждение почты, вход и роли — обычные SQL-запросы."""
import secrets
import os
from datetime import datetime, timezone, timedelta
from fastapi import APIRouter, Depends, HTTPException, Response
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from app.database import get_db, one, many
from app.validation import Register, Credentials, Verify, Refresh, RoleChange, BanChange, Identity
from app.account_security import (USER_SELECT, hash_password, password_matches, DUMMY_HASH, unauthorized,
    public_user, get_user, token_user, new_session, verification_digest, promote_creators)
from app.mail_delivery import send_verification

router = APIRouter(prefix="/auth", tags=["Аккаунт"])
oauth2 = OAuth2PasswordBearer(tokenUrl="/auth/login")
optional_oauth2 = OAuth2PasswordBearer(tokenUrl="/auth/login", auto_error=False)


def current_user(token=Depends(oauth2), db=Depends(get_db)):
    return token_user(db, token)


def optional_user(token=Depends(optional_oauth2), db=Depends(get_db)):
    return token_user(db, token) if token else None


def require_admin(user=Depends(current_user)):
    if user["role_name"] != "admin":
        raise HTTPException(403, "Доступ только администратору")
    return user


def require_moderator(user=Depends(current_user)):
    if user["role_name"] not in ("moderator","admin"):
        raise HTTPException(403, "Доступ только модератору или администратору")
    return user


def issue_verification(db, user):
    token = secrets.token_urlsafe(32)
    db.execute("""UPDATE users SET verify_hash=%s, verify_until=now()+interval '30 minutes',
        verify_sent_at=now() WHERE id=%s""", (verification_digest(token), user["id"]))
    send_verification(user["email"], token, user["invited"])


def create_pending(db, identity, password=None):
    if os.getenv("FANDOM_DEMO") == "1":
        raise HTTPException(403, "Демо-режим: используйте учебные аккаунты из окна запуска. Для настоящей регистрации запустите START.bat.")
    row = one(db, """INSERT INTO users(username,email,password_hash,role_id,invited)
        VALUES (%s,%s,%s,(SELECT id FROM roles WHERE name='user'),%s)
        ON CONFLICT DO NOTHING RETURNING *""",
        (identity.username.lower(),identity.email.lower(),hash_password(password or secrets.token_urlsafe(40)),password is None))
    if not row:
        raise HTTPException(409, "Имя пользователя или email уже заняты")
    issue_verification(db, row)
    db.commit()
    return public_user(get_user(db, row["id"]))


@router.post("/register", status_code=201, summary="Регистрация")
def register(data: Register, db=Depends(get_db)):
    return create_pending(db, data, data.password)


@router.post("/resend", summary="Отправить письмо повторно")
def resend(data: Credentials, db=Depends(get_db)):
    user = one(db, USER_SELECT+" WHERE lower(u.username)=%s OR lower(u.email)=%s FOR UPDATE OF u",
               (data.username.lower(), data.username.lower()))
    valid = password_matches(data.password, user["password_hash"] if user else DUMMY_HASH)
    if not user or not valid or user["invited"]:
        raise unauthorized()
    if user["email_verified"]:
        return {"message":"Email уже подтверждён"}
    if user["verify_sent_at"] and datetime.now(timezone.utc)-user["verify_sent_at"] < timedelta(minutes=1):
        raise HTTPException(429,"Повторите через минуту")
    issue_verification(db, user)
    db.commit()
    return {"message":"Письмо отправлено"}


@router.post("/verify", summary="Подтвердить email")
def verify(data: Verify, db=Depends(get_db)):
    user = one(db, """SELECT * FROM users WHERE verify_hash=%s AND verify_until>now()
        AND NOT email_verified FOR UPDATE""", (verification_digest(data.token),))
    if not user:
        raise HTTPException(400, "Ссылка недействительна или уже использована")
    if user["invited"] and not data.password:
        raise HTTPException(400, "Придумайте пароль длиной от 15 символов")
    if user["invited"]:
        db.execute("UPDATE users SET password_hash=%s WHERE id=%s", (hash_password(data.password), user["id"]))
    db.execute("""UPDATE users SET email_verified=TRUE, invited=FALSE,
        verify_hash=NULL, verify_until=NULL, token_version=token_version+1 WHERE id=%s""", (user["id"],))
    db.commit()
    return {"message":"Почта подтверждена. Теперь можно войти."}


@router.post("/login", summary="Вход")
def login(form: OAuth2PasswordRequestForm=Depends(), db=Depends(get_db)):
    if len(form.password)>128 or len(form.username)>255:
        raise unauthorized()
    login_name = form.username.lower().strip()
    user = one(db, USER_SELECT+" WHERE lower(u.username)=%s OR lower(u.email)=%s", (login_name,login_name))
    if not password_matches(form.password, user["password_hash"] if user else DUMMY_HASH) or not user:
        raise unauthorized()
    user = get_user(db,user["id"],lock=True)
    if not user or user["is_banned"]:
        raise unauthorized()
    if not user["email_verified"]:
        raise HTTPException(403,"Подтвердите email. Если письмо потерялось, отправьте его повторно.")
    return new_session(db,user)


@router.post("/refresh", summary="Продлить сессию")
def refresh(data: Refresh, db=Depends(get_db)):
    return new_session(db,token_user(db,data.refresh_token,"refresh",lock=True))


@router.get("/me", summary="Мой профиль")
def me(user=Depends(current_user)):
    return public_user(user)


@router.post("/logout", status_code=204, response_class=Response, summary="Выход")
def logout(user=Depends(current_user), db=Depends(get_db)):
    db.execute("UPDATE users SET token_version=token_version+1 WHERE id=%s", (user["id"],))
    db.commit()
    return Response(status_code=204)


@router.get("/users/export", summary="Экспорт пользователей")
def export_users(admin=Depends(require_admin),db=Depends(get_db)):
    promote_creators(db)
    return [public_user(u) for u in many(db, USER_SELECT+" ORDER BY u.id")]


@router.post("/users/import", summary="Пригласить пользователей")
def import_users(data:list[Identity], admin=Depends(require_admin),db=Depends(get_db)):
    if not 1<=len(data)<=10:
        raise HTTPException(422,"От 1 до 10 приглашений за один запрос")
    results=[]
    for identity in data:
        try:
            results.append({"username":identity.username,"user":create_pending(db,identity)})
        except HTTPException as exc:
            db.rollback()
            results.append({"username":identity.username,"error":exc.detail})
    return results


@router.put("/users/{user_id}/role", summary="Изменить роль")
def set_role(user_id:int,data:RoleChange,admin=Depends(require_admin),db=Depends(get_db)):
    if admin["id"]==user_id:
        raise HTTPException(403,"Нельзя менять свою роль")
    target=get_user(db,user_id,lock=True)
    if not target:
        raise HTTPException(404,"Пользователь не найден")
    # Выбор «Участник» снимает повышенную роль и отключает автоповышение.
    # Выбор «auto» возвращает обычное правило 24 часов.
    automatic = data.role == "auto"
    role = "user" if automatic else data.role
    db.execute("""UPDATE users SET role_id=(SELECT id FROM roles WHERE name=%s),
        role_manually_set=%s, token_version=token_version+1 WHERE id=%s""",
        (role, not automatic, user_id))
    result = public_user(get_user(db,user_id))
    db.commit()
    return result


@router.put("/users/{user_id}/ban", summary="Блокировка пользователя")
def set_ban(user_id:int,data:BanChange,moderator=Depends(require_moderator),db=Depends(get_db)):
    target=get_user(db,user_id,lock=True)
    if not target:
        raise HTTPException(404,"Пользователь не найден")
    if user_id==moderator["id"] or target["role_name"]=="admin" or (target["role_name"]=="moderator" and moderator["role_name"]!="admin"):
        raise HTTPException(403,"Нельзя блокировать этого пользователя")
    if target["is_banned"] != data.is_banned:
        db.execute("UPDATE users SET is_banned=%s,token_version=token_version+1 WHERE id=%s",(data.is_banned,user_id))
        if data.is_banned:
            db.execute("INSERT INTO bans(user_id,banned_by,reason) VALUES (%s,%s,%s)",(user_id,moderator["id"],data.reason))
        else:
            db.execute("UPDATE bans SET is_active=FALSE WHERE user_id=%s AND is_active",(user_id,))
        db.commit()
    return public_user(get_user(db,user_id))
