from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import Date, DateTime, Integer, Numeric, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ...core.columns import created, fk, pk
from ...core.db import Base
from ...shared.models import StoredFile
from ..academics.models import Enrollment, Section, Subject
from ..auth.models import User


class Homework(Base):
    __tablename__ = "homework"

    id: Mapped[int] = pk()
    year_id: Mapped[int] = fk("academic_years.id")
    section_id: Mapped[int] = fk("sections.id")
    subject_id: Mapped[int] = fk("subjects.id")
    title: Mapped[str] = mapped_column(String(200))
    instructions: Mapped[str] = mapped_column(Text, default="")
    due_date: Mapped[date] = mapped_column(Date, index=True)
    max_marks: Mapped[int | None] = mapped_column(Integer)
    created_by_id: Mapped[int | None] = fk("users.id", "SET NULL", index=False)
    created_at: Mapped[datetime] = created()

    section: Mapped[Section] = relationship(lazy="joined", innerjoin=True)
    subject: Mapped[Subject] = relationship(lazy="joined", innerjoin=True)
    created_by: Mapped[User | None] = relationship()


class HomeworkSubmission(Base):
    __tablename__ = "homework_submissions"
    __table_args__ = (UniqueConstraint("homework_id", "enrollment_id", name="uq_submission"),)

    id: Mapped[int] = pk()
    homework_id: Mapped[int] = fk("homework.id", "CASCADE", index=False)
    enrollment_id: Mapped[int] = fk("enrollments.id")
    answer: Mapped[str] = mapped_column(Text, default="")
    file_id: Mapped[int | None] = fk("stored_files.id", "SET NULL", index=False)
    submitted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    marks: Mapped[Decimal | None] = mapped_column(Numeric(6, 2))
    feedback: Mapped[str] = mapped_column(Text, default="")
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    homework: Mapped[Homework] = relationship()
    enrollment: Mapped[Enrollment] = relationship()
    file: Mapped[StoredFile | None] = relationship()
