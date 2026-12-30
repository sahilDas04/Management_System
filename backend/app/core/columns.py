"""Column helpers for the table definitions."""

import enum
from datetime import datetime

from sqlalchemy import BigInteger, DateTime, Enum, ForeignKey, func
from sqlalchemy.orm import Mapped, mapped_column


def str_enum(cls: type[enum.StrEnum]) -> Enum:
    return Enum(cls, native_enum=False, length=12, name=cls.__name__.lower())


def pk() -> Mapped[int]:
    return mapped_column(BigInteger, primary_key=True)


def fk(target: str, ondelete: str = "RESTRICT", **kw) -> Mapped[int]:
    kw.setdefault("index", True)
    return mapped_column(BigInteger, ForeignKey(target, ondelete=ondelete), **kw)


def created() -> Mapped[datetime]:
    return mapped_column(DateTime(timezone=True), server_default=func.now())


def updated() -> Mapped[datetime]:
    return mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
