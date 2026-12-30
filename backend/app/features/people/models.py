from datetime import date, datetime
from typing import TYPE_CHECKING

from sqlalchemy import BigInteger, Date, ForeignKey, Index, String, Text, func, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ...core.columns import created, fk, pk, updated
from ...core.db import Base
from ..auth.models import User

if TYPE_CHECKING:
    from ..academics.models import Enrollment, TeachingAssignment


class Guardianship(Base):
    __tablename__ = "guardianships"

    user_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    student_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("students.id", ondelete="CASCADE"), primary_key=True, index=True
    )


class Student(Base):
    __tablename__ = "students"
    __table_args__ = (
        Index("uq_students_admission_lower", func.lower(text("admission_number")), unique=True),
    )

    id: Mapped[int] = pk()
    user_id: Mapped[int] = fk("users.id", unique=True, index=False)
    admission_number: Mapped[str] = mapped_column(String(30))
    date_of_birth: Mapped[date | None] = mapped_column(Date)
    address: Mapped[str] = mapped_column(Text, default="")
    guardian_name: Mapped[str] = mapped_column(String(150), default="")
    guardian_phone: Mapped[str] = mapped_column(String(20), default="")
    admission_date: Mapped[date] = mapped_column(Date)
    photo_id: Mapped[int | None] = fk("stored_files.id", "SET NULL", index=False)
    created_at: Mapped[datetime] = created()
    updated_at: Mapped[datetime] = updated()

    user: Mapped[User] = relationship(back_populates="student", lazy="joined", innerjoin=True)
    parents: Mapped[list[User]] = relationship(secondary="guardianships", back_populates="children")
    enrollments: Mapped[list["Enrollment"]] = relationship(
        back_populates="student", passive_deletes="all"
    )

    @property
    def current_enrollment(self) -> "Enrollment | None":
        if not self.enrollments:
            return None
        return max(self.enrollments, key=lambda e: (e.year.is_current, e.year.start_date))


class Teacher(Base):
    __tablename__ = "teachers"
    __table_args__ = (
        Index("uq_teachers_employee_lower", func.lower(text("employee_id")), unique=True),
    )

    id: Mapped[int] = pk()
    user_id: Mapped[int] = fk("users.id", unique=True, index=False)
    employee_id: Mapped[str] = mapped_column(String(30))
    qualification: Mapped[str] = mapped_column(String(150), default="")
    joining_date: Mapped[date] = mapped_column(Date)
    address: Mapped[str] = mapped_column(Text, default="")
    photo_id: Mapped[int | None] = fk("stored_files.id", "SET NULL", index=False)
    created_at: Mapped[datetime] = created()
    updated_at: Mapped[datetime] = updated()

    user: Mapped[User] = relationship(back_populates="teacher", lazy="joined", innerjoin=True)
    assignments: Mapped[list["TeachingAssignment"]] = relationship(
        back_populates="teacher", passive_deletes="all"
    )
