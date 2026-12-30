import enum
from datetime import date, datetime

from sqlalchemy import CheckConstraint, Date, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ...core.columns import created, fk, pk, str_enum, updated
from ...core.db import Base
from ..academics.models import Enrollment
from ..auth.models import User


class AttendanceStatus(enum.StrEnum):
    PRESENT = "PRESENT"
    ABSENT = "ABSENT"
    LATE = "LATE"
    LEAVE = "LEAVE"


class LeaveStatus(enum.StrEnum):
    PENDING = "PENDING"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    CANCELLED = "CANCELLED"


class Attendance(Base):
    __tablename__ = "attendance"
    __table_args__ = (UniqueConstraint("enrollment_id", "date", name="uq_attendance_day"),)

    id: Mapped[int] = pk()
    enrollment_id: Mapped[int] = fk("enrollments.id", index=False)
    date: Mapped[date] = mapped_column(Date, index=True)
    status: Mapped[AttendanceStatus] = mapped_column(str_enum(AttendanceStatus))
    remarks: Mapped[str] = mapped_column(String(200), default="")
    marked_by_id: Mapped[int | None] = fk("users.id", "SET NULL", index=False)
    updated_at: Mapped[datetime] = updated()

    enrollment: Mapped[Enrollment] = relationship()


class LeaveRequest(Base):
    __tablename__ = "leave_requests"
    __table_args__ = (CheckConstraint("end_date >= start_date", name="ck_leave_dates"),)

    id: Mapped[int] = pk()
    enrollment_id: Mapped[int] = fk("enrollments.id")
    start_date: Mapped[date] = mapped_column(Date)
    end_date: Mapped[date] = mapped_column(Date)
    reason: Mapped[str] = mapped_column(String(500))
    status: Mapped[LeaveStatus] = mapped_column(str_enum(LeaveStatus), default=LeaveStatus.PENDING)
    requested_by_id: Mapped[int | None] = fk("users.id", "SET NULL", index=False)
    decided_by_id: Mapped[int | None] = fk("users.id", "SET NULL", index=False)
    decision_note: Mapped[str] = mapped_column(String(300), default="")
    created_at: Mapped[datetime] = created()

    enrollment: Mapped[Enrollment] = relationship()
    requested_by: Mapped[User | None] = relationship(foreign_keys=[requested_by_id])
    decided_by: Mapped[User | None] = relationship(foreign_keys=[decided_by_id])
