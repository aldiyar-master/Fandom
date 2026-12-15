import os
from datetime import datetime, timedelta, timezone

import jwt
from jwt.exceptions import InvalidTokenError
from pwdlib import PasswordHash
from pwdlib.exceptions import PwdlibError
from fastapi import HTTPException
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.repositories import user as repo
from app.schemas.auth import UserCreate

password_hash = PasswordHash.recommended()
ACCESS_MINUTES = 15
REFRESH_DAYS = 7
# Used for equal-cost password verification when the username does not exist.
DUMMY_HASH = password_hash.hash("not-a-real-user-password")


def secret():
    key = os.getenv("JWT_SECRET", "")
    if len(key) < 32 or key == "CHANGE_ME_GENERATE_A_RANDOM_SECRET":
        raise RuntimeError("Set JWT_SECRET in .env (at least 32 characters)")
    return key


def unauthorized():
    return HTTPException(401, "Invalid or expired credentials",
                         headers={"WWW-Authenticate": "Bearer"})


def register(db: Session, data: UserCreate):
    username = data.username.lower()
    email = str(data.email).lower()
    if repo.find_by_username(db, username) or repo.find_by_email(db, email):
        raise HTTPException(409, "Username or email already exists")

    role = repo.find_role(db, "user")
    if role is None:
        raise HTTPException(500, "Default role not found")

    user = repo.add(db, {
        "username": username,
        "email": email,
        "password_hash": password_hash.hash(data.password),
        "role_id": role.id
    })
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Username or email already exists")
    db.refresh(user)
    return user


def make_token(user, kind: str, lifetime: timedelta):
    return jwt.encode({
        "sub": str(user.id),
        "type": kind,
        "ver": user.token_version,
        "exp": datetime.now(timezone.utc) + lifetime
    }, secret(), algorithm="HS256")


def make_pair(user):
    return {
        "access_token": make_token(user, "access", timedelta(minutes=ACCESS_MINUTES)),
        "refresh_token": make_token(user, "refresh", timedelta(days=REFRESH_DAYS)),
        "token_type": "bearer"
    }


def token_user(db: Session, token: str, kind: str, lock: bool = False):
    try:
        data = jwt.decode(token, secret(), algorithms=["HS256"],
                          options={"require": ["sub", "type", "ver", "exp"]})
        if data["type"] != kind:
            raise unauthorized()
        user_id = int(data["sub"])
    except (InvalidTokenError, ValueError, TypeError):
        raise unauthorized()

    user = repo.find_by_id(db, user_id, lock)
    if user is None or user.is_banned or user.token_version != data["ver"]:
        raise unauthorized()
    return user


def new_session(db: Session, user):

    user.token_version += 1
    tokens = make_pair(user)
    db.commit()
    return tokens


def login(db: Session, username: str, password: str):
    if len(password) > 128:
        raise unauthorized()
    user = repo.find_by_username(db, username.lower())
    stored_hash = user.password_hash if user else DUMMY_HASH
    try:
        valid = password_hash.verify(password, stored_hash)
    except PwdlibError:
        valid = False
    if not valid or user is None:
        raise unauthorized()
    user = repo.find_by_id(db, user.id, lock=True)
    if user is None or user.is_banned:
        raise unauthorized()
    return new_session(db, user)


def refresh(db: Session, token: str):
    user = token_user(db, token, "refresh", lock=True)
    return new_session(db, user)


def logout(db: Session, user):
    user = repo.find_by_id(db, user.id, lock=True)
    user.token_version += 1
    db.commit()


def target_user(db: Session, user_id: int):
    user = repo.find_by_id(db, user_id, lock=True)
    if user is None:
        raise HTTPException(404, "User not found")
    return user


def change_role(db: Session, actor, user_id: int, role_name: str):
    if actor.id == user_id:
        raise HTTPException(403, "Cannot change your own role")
    user = target_user(db, user_id)
    role = repo.find_role(db, role_name)
    if role is None:
        raise HTTPException(404, "Role not found")
    if user.role_id != role.id:
        user.role_id = role.id
        user.token_version += 1
        db.commit()
        db.refresh(user)
    return user


def change_ban(db: Session, actor, user_id: int, is_banned: bool):
    user = target_user(db, user_id)
    if actor.id == user.id or user.role.name == "admin":
        raise HTTPException(403, "Cannot ban this user")
    if actor.role.name == "moderator" and user.role.name == "moderator":
        raise HTTPException(403, "Cannot ban another moderator")
    if user.is_banned != is_banned:
        user.is_banned = is_banned
        user.token_version += 1
        db.commit()
        db.refresh(user)
    return user
