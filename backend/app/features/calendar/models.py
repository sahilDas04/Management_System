import enum
from datetime import date

from sqlalchemy import CheckConstraint, Date, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from ...core.columns import pk, str_enum
from ...core.db import Base


class EventKind(enum.StrEnum):
    HOLIDAY = "HOLIDAY"
    EVENT = "EVENT"
    MEETING = "MEETING"


class CalendarEvent(Base):
    __tablename__ = "calendar_events"
    __table_args__ = (CheckConstraint("end_date >= start_date", name="ck_event_dates"),)

    id: Mapped[int] = pk()
    title: Mapped[str] = mapped_column(String(150))
    kind: Mapped[EventKind] = mapped_column(str_enum(EventKind))
    start_date: Mapped[date] = mapped_column(Date, index=True)
    end_date: Mapped[date] = mapped_column(Date)
    description: Mapped[str] = mapped_column(Text, default="")
