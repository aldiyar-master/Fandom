from typing import Literal
import re
from pydantic import BaseModel, ConfigDict, Field, field_validator


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Identity(Input):
    username: str = Field(min_length=3, max_length=50, pattern=r"^[a-zA-Z0-9_]+$")
    email: str = Field(min_length=5, max_length=255)

    @field_validator("email")
    @classmethod
    def check_email(cls, value):
        # Синтаксис — только первый фильтр; владение проверяется письмом.
        if not re.fullmatch(r"[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+", value):
            raise ValueError("Введите корректный email")
        local, domain = value.rsplit("@", 1)
        if len(local) > 64 or ".." in local or local.startswith(".") or local.endswith(".") or any(p.startswith("-") or p.endswith("-") for p in domain.split(".")):
            raise ValueError("Введите корректный email")
        return value.lower()


class Register(Identity):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=False)
    password: str = Field(min_length=15, max_length=128)


class Credentials(Input):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=False)
    username: str = Field(min_length=3, max_length=255)
    password: str = Field(min_length=1, max_length=128)


class Verify(Input):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=False)
    token: str = Field(min_length=32, max_length=128)
    password: str | None = Field(default=None, min_length=15, max_length=128)


class Refresh(Input):
    refresh_token: str


class RoleChange(Input):
    role: Literal["user", "creator", "moderator", "admin", "auto"]


class BanChange(Input):
    is_banned: bool
    reason: str = Field(default="Решение модератора", min_length=1, max_length=1000)


class FandomInput(Input):
    name: str = Field(min_length=1, max_length=100)
    category: str = Field(default="Other", min_length=1, max_length=100)
    members: int = Field(default=0, ge=0, le=2147483647)
    description: str | None = Field(default=None, max_length=2000)


class ThreadInput(Input):
    title: str = Field(min_length=1, max_length=200)
    content: str = Field(min_length=1, max_length=10000)


class MessageInput(Input):
    content: str = Field(min_length=1, max_length=4000)


class ReportInput(Input):
    kind: Literal["thread", "comment", "artwork", "message", "user"]
    target_id: int = Field(gt=0)
    reason: str = Field(min_length=3, max_length=1000)


class ReportDecision(Input):
    status: Literal["resolved", "rejected"]


class FandomImport(FandomInput):
    # Экспорт JSON содержит служебные поля id, image_path и joined_members.
    # При импорте они игнорируются, SQL назначает новый ID.
    model_config = ConfigDict(extra="ignore", str_strip_whitespace=True)
