import enum
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import CheckConstraint, Date, Integer, Numeric, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ...core.columns import created, fk, pk, str_enum
from ...core.db import Base
from ..academics.models import AcademicYear, Classroom, Enrollment
from ..auth.models import User


class PaymentMethod(enum.StrEnum):
    CASH = "CASH"
    CARD = "CARD"
    BANK = "BANK"
    ONLINE = "ONLINE"
    OTHER = "OTHER"


class FeeType(Base):
    __tablename__ = "fee_types"

    id: Mapped[int] = pk()
    name: Mapped[str] = mapped_column(String(100), unique=True)
    description: Mapped[str] = mapped_column(Text, default="")


class FeeStructure(Base):
    __tablename__ = "fee_structures"
    __table_args__ = (
        UniqueConstraint("fee_type_id", "year_id", "classroom_id", name="uq_fee_structure"),
        CheckConstraint("amount > 0 AND late_fee_amount >= 0", name="ck_fee_amount"),
        CheckConstraint("late_fee_after_days >= 0", name="ck_late_days"),
    )

    id: Mapped[int] = pk()
    fee_type_id: Mapped[int] = fk("fee_types.id", index=False)
    year_id: Mapped[int] = fk("academic_years.id")
    classroom_id: Mapped[int] = fk("classrooms.id")
    amount: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    due_date: Mapped[date] = mapped_column(Date)
    late_fee_amount: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=0)
    late_fee_after_days: Mapped[int] = mapped_column(Integer, default=0)

    fee_type: Mapped[FeeType] = relationship(lazy="joined", innerjoin=True)
    year: Mapped[AcademicYear] = relationship(lazy="joined", innerjoin=True)
    classroom: Mapped[Classroom] = relationship(lazy="joined", innerjoin=True)


class StudentFee(Base):
    __tablename__ = "student_fees"
    __table_args__ = (
        UniqueConstraint("enrollment_id", "fee_structure_id", name="uq_student_fee"),
        CheckConstraint("amount_due >= 0", name="ck_amount_due"),
    )

    id: Mapped[int] = pk()
    enrollment_id: Mapped[int] = fk("enrollments.id", index=False)
    fee_structure_id: Mapped[int] = fk("fee_structures.id")
    amount_due: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    due_date: Mapped[date] = mapped_column(Date, index=True)
    created_at: Mapped[datetime] = created()

    enrollment: Mapped[Enrollment] = relationship()
    structure: Mapped[FeeStructure] = relationship()
    payments: Mapped[list["Payment"]] = relationship(
        back_populates="student_fee", order_by="Payment.id.desc()", passive_deletes="all"
    )


class Payment(Base):
    __tablename__ = "payments"
    __table_args__ = (CheckConstraint("amount > 0", name="ck_payment_amount"),)

    id: Mapped[int] = pk()
    student_fee_id: Mapped[int] = fk("student_fees.id")
    amount: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    payment_date: Mapped[date] = mapped_column(Date, index=True)
    method: Mapped[PaymentMethod] = mapped_column(str_enum(PaymentMethod))
    reference: Mapped[str] = mapped_column(String(100), default="")
    receipt_number: Mapped[str] = mapped_column(String(40), unique=True)
    notes: Mapped[str] = mapped_column(Text, default="")
    received_by_id: Mapped[int | None] = fk("users.id", "SET NULL", index=False)
    created_at: Mapped[datetime] = created()

    student_fee: Mapped[StudentFee] = relationship(back_populates="payments")
    received_by: Mapped[User | None] = relationship()
