from typing import Literal
from pydantic import BaseModel, ConfigDict, EmailStr, Field


class UserCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    username: str = Field(min_length=3, max_length=50, pattern=r"^[a-zA-Z0-9_]+$")
    email: EmailStr = Field(max_length=255)
    password: str = Field(min_length=15, max_length=128)


class RoleRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    name: str


class UserRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    username: str
    email: str
    role_id: int
    role: RoleRead
    is_banned: bool


class TokenPair(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"


class RefreshRequest(BaseModel):
    refresh_token: str


class RoleUpdate(BaseModel):
    role: Literal["user", "creator", "moderator", "admin"]


class BanUpdate(BaseModel):
    is_banned: bool
