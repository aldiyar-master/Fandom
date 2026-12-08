
from sqlalchemy import (
    Column,
    Integer,
    String,
    Text,
    Boolean,
    DateTime,
    ForeignKey,
    func,
    text
)

from sqlalchemy.orm import relationship
from app.database import Base


# Модель ролей
class Role(Base):
    __tablename__ = "roles"

    id = Column(Integer, primary_key=True)
    name = Column(String(30), nullable=False, unique=True)

    users = relationship("User", back_populates="role")


# Модель пользователей
class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True)

    username = Column(
        String(50), nullable=False, unique=True
    )

    email = Column(
        String(255), nullable=False, unique=True
    )

    password_hash = Column(Text, nullable=False)

    role_id = Column(
        Integer, ForeignKey("roles.id"), nullable=False
    )

    is_banned = Column(
        Boolean, nullable=False, server_default=text("false")
    )

    created_at = Column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now()
    )

    role = relationship("Role", back_populates="users")


# Модель фандомов
class Fandom(Base):
    __tablename__ = "fandoms"

    id = Column(Integer, primary_key=True)

    name = Column(
        String(100), nullable=False, unique=True
    )

    category = Column(String(100), nullable=False)

    members = Column(
        Integer, nullable=False, server_default=text("0")
    )

    description = Column(Text)

    created_at = Column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now()
    )
