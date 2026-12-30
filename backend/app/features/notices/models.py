import enum
from datetime import date, datetime

from sqlalchemy import Boolean, CheckConstraint, Date, Index, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ...core.columns import created, fk, pk, str_enum, updated
from ...core.db import Base
from ..academics.models import Classroom
from ..auth.models import User


class Audience(enum.StrEnum):
    ALL = "ALL"
    TEACHERS = "TEACHERS"
    STUDENTS = "STUDENTS"
    CLASS = "CLASS"


class Notice(Base):
    __tablename__ = "notices"
    __table_args__ = (
        CheckConstraint("expiry_date >= publish_date", name="ck_notice_dates"),
        Index("ix_notices_live", "is_published", "publish_date"),
    )

    id: Mapped[int] = pk()
    title: Mapped[str] = mapped_column(String(200))
    description: Mapped[str] = mapped_column(Text)
    publish_date: Mapped[date] = mapped_column(Date)
    expiry_date: Mapped[date | None] = mapped_column(Date)
    audience: Mapped[Audience] = mapped_column(str_enum(Audience))
    classroom_id: Mapped[int | None] = fk("classrooms.id", index=False)
    is_published: Mapped[bool] = mapped_column(Boolean, default=False)
    author_id: Mapped[int | None] = fk("users.id", "SET NULL")
    created_at: Mapped[datetime] = created()
    updated_at: Mapped[datetime] = updated()

    classroom: Mapped[Classroom | None] = relationship()
    author: Mapped[User | None] = relationship()
