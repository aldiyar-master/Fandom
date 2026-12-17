"""Пароли и JWT. Ранее созданные Argon2-пароли продолжают работать."""
import hashlib
import hmac
import os
import secrets
from datetime import datetime, timedelta, timezone
import jwt
from fastapi import HTTPException
from app.database import one

USER_SELECT = """SELECT u.*, r.name AS role_name FROM users u JOIN roles r ON r.id=u.role_id"""


def hash_password(password):
    salt = secrets.token_bytes(16)
    digest = hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=1)
    return "scrypt$" + salt.hex() + "$" + digest.hex()


def password_matches(password, stored):
    try:
        if stored.startswith("scrypt$"):
            _, salt, digest = stored.split("$")
            calculated = hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt), n=2**14, r=8, p=1)
            return hmac.compare_digest(calculated, bytes.fromhex(digest))
        if stored.startswith("$argon2"):
            from pwdlib import PasswordHash
            return PasswordHash.recommended().verify(password, stored)
    except Exception:
        return False
    return False


DUMMY_HASH = hash_password("not-a-real-password")


def unauthorized():
    return HTTPException(401, "Неверный логин, пароль или истёкшая сессия", headers={"WWW-Authenticate":"Bearer"})


def secret():
    key = os.getenv("JWT_SECRET", "")
    if len(key) < 32 or key.startswith("CHANGE_ME"):
        raise HTTPException(503, "Сначала настройте JWT_SECRET в .env")
    return key


def public_user(user):
    return {k: user[k] for k in ("id", "username", "email", "role_id", "is_banned", "email_verified",
                                 "created_at", "role_manually_set")} | {
        "role": {"name": user["role_name"]},
        "creator_available_at": user["created_at"] + timedelta(hours=24),
    }


def promote_creators(db, user_id=None):
    """Чистый SQL: выдаём creator через 24 часа, если админ не зафиксировал роль."""
    query = """UPDATE users SET role_id=(SELECT id FROM roles WHERE name='creator')
        WHERE role_id=(SELECT id FROM roles WHERE name='user')
          AND email_verified AND NOT is_banned AND NOT role_manually_set
          AND created_at <= now() - interval '24 hours'"""
    if user_id is None:
        db.execute(query)
    else:
        db.execute(query + " AND id=%s", (user_id,))


def get_user(db, user_id, lock=False):
    # При входе, открытии профиля и запросах с токеном проверяем срок.
    # Версию токена при автоматическом повышении менять не нужно:
    # актуальная роль всегда считывается из PostgreSQL.
    promote_creators(db, user_id)
    return one(db, USER_SELECT + " WHERE u.id=%s" + (" FOR UPDATE OF u" if lock else ""), (user_id,))


def token_user(db, token, kind="access", lock=False):
    try:
        data = jwt.decode(token, secret(), algorithms=["HS256"], options={"require":["sub","type","ver","exp"]})
        if data["type"] != kind:
            raise unauthorized()
        uid = int(data["sub"])
    except (jwt.InvalidTokenError, TypeError, ValueError):
        raise unauthorized() from None
    user = get_user(db, uid, lock)
    if not user or not user["email_verified"] or user["is_banned"] or user["token_version"] != data["ver"]:
        raise unauthorized()
    return user


def new_session(db, user):
    key = secret()
    row = one(db, "UPDATE users SET token_version=token_version+1 WHERE id=%s RETURNING token_version", (user["id"],))
    def make(kind, delta):
        return jwt.encode({"sub":str(user["id"]), "type":kind, "ver":row["token_version"],
                           "exp":datetime.now(timezone.utc)+delta, "jti":secrets.token_hex(12)}, key, algorithm="HS256")
    pair = {"access_token":make("access", timedelta(minutes=15)), "refresh_token":make("refresh", timedelta(days=7)), "token_type":"bearer"}
    db.commit()
    return pair


def verification_digest(token):
    return hashlib.sha256(token.encode()).hexdigest()
