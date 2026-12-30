from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import Boolean, CheckConstraint, Date, Integer, Numeric, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ...core.columns import fk, pk, updated
from ...core.db import Base
from ..academics.models import AcademicYear, Section, Subject


class GradeScale(Base):
    __tablename__ = "grade_scales"
    __table_args__ = (
        CheckConstraint(
            "min_percentage >= 0 AND max_percentage <= 100 AND max_percentage >= min_percentage",
            name="ck_grade_range",
        ),
    )

    id: Mapped[int] = pk()
    name: Mapped[str] = mapped_column(String(50), unique=True)
    min_percentage: Mapped[Decimal] = mapped_column(Numeric(5, 2))
    max_percentage: Mapped[Decimal] = mapped_column(Numeric(5, 2))
    grade: Mapped[str] = mapped_column(String(5))
    grade_point: Mapped[Decimal | None] = mapped_column(Numeric(4, 2))


class Exam(Base):
    __tablename__ = "exams"
    __table_args__ = (
        UniqueConstraint("name", "year_id", name="uq_exam_name_year"),
        CheckConstraint("end_date >= start_date", name="ck_exam_dates"),
    )

    id: Mapped[int] = pk()
    name: Mapped[str] = mapped_column(String(150))
    year_id: Mapped[int] = fk("academic_years.id")
    start_date: Mapped[date] = mapped_column(Date)
    end_date: Mapped[date] = mapped_column(Date)
    is_published: Mapped[bool] = mapped_column(Boolean, default=False)

    year: Mapped[AcademicYear] = relationship(lazy="joined", innerjoin=True)
    subjects: Mapped[list["ExamSubject"]] = relationship(
        back_populates="exam", passive_deletes="all"
    )


class ExamSubject(Base):
    __tablename__ = "exam_subjects"
    __table_args__ = (
        UniqueConstraint("exam_id", "section_id", "subject_id", name="uq_exam_subject"),
        CheckConstraint(
            "max_marks > 0 AND pass_marks >= 0 AND pass_marks <= max_marks", name="ck_exam_marks"
        ),
    )

    id: Mapped[int] = pk()
    exam_id: Mapped[int] = fk("exams.id", index=False)
    section_id: Mapped[int] = fk("sections.id")
    subject_id: Mapped[int] = fk("subjects.id")
    max_marks: Mapped[int] = mapped_column(Integer, default=100)
    pass_marks: Mapped[int] = mapped_column(Integer, default=40)

    exam: Mapped[Exam] = relationship(back_populates="subjects")
    section: Mapped[Section] = relationship(lazy="joined", innerjoin=True)
    subject: Mapped[Subject] = relationship(lazy="joined", innerjoin=True)


class Mark(Base):
    __tablename__ = "marks"
    __table_args__ = (
        UniqueConstraint("exam_subject_id", "enrollment_id", name="uq_mark"),
        CheckConstraint("marks_obtained >= 0", name="ck_mark_positive"),
    )

    id: Mapped[int] = pk()
    exam_subject_id: Mapped[int] = fk("exam_subjects.id", index=False)
    enrollment_id: Mapped[int] = fk("enrollments.id")
    marks_obtained: Mapped[Decimal | None] = mapped_column(Numeric(6, 2))
    is_absent: Mapped[bool] = mapped_column(Boolean, default=False)
    updated_at: Mapped[datetime] = updated()
