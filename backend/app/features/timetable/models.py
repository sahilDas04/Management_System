import enum
from datetime import time

from sqlalchemy import CheckConstraint, Time
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ...core.columns import fk, pk, str_enum
from ...core.db import Base
from ..academics.models import AcademicYear, Section, Subject
from ..people.models import Teacher


class Day(enum.StrEnum):
    MON = "MON"
    TUE = "TUE"
    WED = "WED"
    THU = "THU"
    FRI = "FRI"
    SAT = "SAT"


class TimetableEntry(Base):
    __tablename__ = "timetable_entries"
    __table_args__ = (CheckConstraint("end_time > start_time", name="ck_slot_times"),)

    id: Mapped[int] = pk()
    year_id: Mapped[int] = fk("academic_years.id")
    section_id: Mapped[int] = fk("sections.id")
    subject_id: Mapped[int] = fk("subjects.id")
    teacher_id: Mapped[int] = fk("teachers.id")
    day: Mapped[Day] = mapped_column(str_enum(Day))
    start_time: Mapped[time] = mapped_column(Time)
    end_time: Mapped[time] = mapped_column(Time)

    year: Mapped[AcademicYear] = relationship()
    section: Mapped[Section] = relationship(lazy="joined", innerjoin=True)
    subject: Mapped[Subject] = relationship(lazy="joined", innerjoin=True)
    teacher: Mapped[Teacher] = relationship(lazy="joined", innerjoin=True)
