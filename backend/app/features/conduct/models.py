import enum
from datetime import date, datetime

from sqlalchemy import Date, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ...core.columns import created, fk, pk, str_enum
from ...core.db import Base
from ..auth.models import User


class BehaviourKind(enum.StrEnum):
    MERIT = "MERIT"
    CONCERN = "CONCERN"


class BehaviourNote(Base):
    __tablename__ = "behaviour_notes"

    id: Mapped[int] = pk()
    student_id: Mapped[int] = fk("students.id")
    kind: Mapped[BehaviourKind] = mapped_column(str_enum(BehaviourKind))
    note: Mapped[str] = mapped_column(String(500))
    date: Mapped[date] = mapped_column(Date)
    author_id: Mapped[int | None] = fk("users.id", "SET NULL", index=False)
    created_at: Mapped[datetime] = created()

    author: Mapped[User | None] = relationship()
