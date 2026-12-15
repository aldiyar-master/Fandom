from fastapi import APIRouter, Depends, HTTPException, Response
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas.auth import (
    UserCreate, UserRead, TokenPair, RefreshRequest, RoleUpdate, BanUpdate
)
from app.services import auth as service

router = APIRouter(prefix="/auth", tags=["Authentication"])
oauth2 = OAuth2PasswordBearer(tokenUrl="/auth/login")


def current_user(token: str = Depends(oauth2), db: Session = Depends(get_db)):
    return service.token_user(db, token, "access")


def require_admin(user=Depends(current_user)):
    if user.role.name != "admin":
        raise HTTPException(403, "Admin role required")
    return user


def require_moderator(user=Depends(current_user)):
    if user.role.name not in ("moderator", "admin"):
        raise HTTPException(403, "Moderator or admin role required")
    return user


@router.post("/register", response_model=UserRead, status_code=201)
def register(data: UserCreate, db: Session = Depends(get_db)):
    return service.register(db, data)


@router.post("/login", response_model=TokenPair)
def login(form: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    return service.login(db, form.username, form.password)


@router.post("/refresh", response_model=TokenPair)
def refresh(data: RefreshRequest, db: Session = Depends(get_db)):
    return service.refresh(db, data.refresh_token)


@router.get("/me", response_model=UserRead)
def me(user=Depends(current_user)):
    return user


@router.post("/logout", status_code=204, response_class=Response)
def logout(user=Depends(current_user), db: Session = Depends(get_db)):
    service.logout(db, user)
    return Response(status_code=204)


@router.put("/users/{user_id}/role", response_model=UserRead)
def set_role(user_id: int, data: RoleUpdate, admin=Depends(require_admin),
             db: Session = Depends(get_db)):
    return service.change_role(db, admin, user_id, data.role)


@router.put("/users/{user_id}/ban", response_model=UserRead)
def set_ban(user_id: int, data: BanUpdate, moderator=Depends(require_moderator),
            db: Session = Depends(get_db)):
    return service.change_ban(db, moderator, user_id, data.is_banned)
