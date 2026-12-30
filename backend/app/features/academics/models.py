"""Years, classes, enrollments and teaching assignments.

A section belongs to exactly one class, so records that concern "a class and a
section" store only the section. That makes mismatched pairs impossible.
"""

from datetime import date, datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Column,
    Date,
    ForeignKey,
    Index,
    Integer,
    String,
    Table,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ...core.columns import created, fk, pk
from ...core.db import Base
from ..people.models import Student, Teacher


class AcademicYear(Base):
    __tablename__ = "academic_years"
    __table_args__ = (
        CheckConstraint("end_date >= start_date", name="ck_year_dates"),
        Index(
            "uq_one_current_year", "is_current", unique=True, postgresql_where=text("is_current")
        ),
    )

    id: Mapped[int] = pk()
    name: Mapped[str] = mapped_column(String(100), unique=True)
    start_date: Mapped[date] = mapped_column(Date)
    end_date: Mapped[date] = mapped_column(Date)
    is_current: Mapped[bool] = mapped_column(Boolean, default=False)


classroom_subjects = Table(
    "classroom_subjects",
    Base.metadata,
    Column("classroom_id", ForeignKey("classrooms.id", ondelete="CASCADE"), primary_key=True),
    Column("subject_id", ForeignKey("subjects.id", ondelete="RESTRICT"), primary_key=True),
)


class Subject(Base):
    __tablename__ = "subjects"

    id: Mapped[int] = pk()
    name: Mapped[str] = mapped_column(String(100))
    code: Mapped[str] = mapped_column(String(20), unique=True)


class Classroom(Base):
    __tablename__ = "classrooms"

    id: Mapped[int] = pk()
    name: Mapped[str] = mapped_column(String(100), unique=True)
    class_teacher_id: Mapped[int | None] = fk("teachers.id", "SET NULL")

    class_teacher: Mapped[Teacher | None] = relationship()
    subjects: Mapped[list[Subject]] = relationship(
        secondary=classroom_subjects, order_by="Subject.name"
    )
    sections: Mapped[list["Section"]] = relationship(
        back_populates="classroom", order_by="Section.name", passive_deletes="all"
    )


class Section(Base):
    __tablename__ = "sections"
    __table_args__ = (UniqueConstraint("classroom_id", "name", name="uq_section_name"),)

    id: Mapped[int] = pk()
    classroom_id: Mapped[int] = fk("classrooms.id", index=False)
    name: Mapped[str] = mapped_column(String(50))

    classroom: Mapped[Classroom] = relationship(
        back_populates="sections", lazy="joined", innerjoin=True
    )

    @property
    def label(self) -> str:
        return f"{self.classroom.name} {self.name}"


class Enrollment(Base):
    __tablename__ = "enrollments"
    __table_args__ = (
        UniqueConstraint("student_id", "year_id", name="uq_enrollment_student_year"),
        UniqueConstraint("year_id", "section_id", "roll_number", name="uq_enrollment_roll"),
        CheckConstraint("roll_number > 0", name="ck_roll_positive"),
    )

    id: Mapped[int] = pk()
    student_id: Mapped[int] = fk("students.id", index=False)
    year_id: Mapped[int] = fk("academic_years.id", index=False)
    section_id: Mapped[int] = fk("sections.id")
    roll_number: Mapped[int] = mapped_column(Integer)
    created_at: Mapped[datetime] = created()

    student: Mapped[Student] = relationship(back_populates="enrollments")
    year: Mapped[AcademicYear] = relationship(lazy="joined", innerjoin=True)
    section: Mapped[Section] = relationship(lazy="joined", innerjoin=True)


class TeachingAssignment(Base):
    __tablename__ = "teaching_assignments"
    __table_args__ = (
        UniqueConstraint(
            "teacher_id", "year_id", "section_id", "subject_id", name="uq_teaching_assignment"
        ),
    )

    id: Mapped[int] = pk()
    teacher_id: Mapped[int] = fk("teachers.id", index=False)
    year_id: Mapped[int] = fk("academic_years.id")
    section_id: Mapped[int] = fk("sections.id")
    subject_id: Mapped[int] = fk("subjects.id")

    teacher: Mapped[Teacher] = relationship(back_populates="assignments")
    year: Mapped[AcademicYear] = relationship(lazy="joined", innerjoin=True)
    section: Mapped[Section] = relationship(lazy="joined", innerjoin=True)
    subject: Mapped[Subject] = relationship(lazy="joined", innerjoin=True)
