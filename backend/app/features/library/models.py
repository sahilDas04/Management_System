from datetime import date

from sqlalchemy import CheckConstraint, Date, Index, Integer, String, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ...core.columns import fk, pk
from ...core.db import Base
from ..people.models import Student


class Book(Base):
    __tablename__ = "books"
    __table_args__ = (CheckConstraint("copies >= 0", name="ck_copies"),)

    id: Mapped[int] = pk()
    title: Mapped[str] = mapped_column(String(200))
    author: Mapped[str] = mapped_column(String(200), default="")
    isbn: Mapped[str] = mapped_column(String(20), default="")
    shelf: Mapped[str] = mapped_column(String(50), default="")
    copies: Mapped[int] = mapped_column(Integer, default=1)


class BookLoan(Base):
    __tablename__ = "book_loans"
    __table_args__ = (
        Index(
            "uq_open_loan",
            "book_id",
            "student_id",
            unique=True,
            postgresql_where=text("returned_on IS NULL"),
        ),
    )

    id: Mapped[int] = pk()
    book_id: Mapped[int] = fk("books.id", index=False)
    student_id: Mapped[int] = fk("students.id")
    issued_on: Mapped[date] = mapped_column(Date)
    due_on: Mapped[date] = mapped_column(Date)
    returned_on: Mapped[date | None] = mapped_column(Date)

    book: Mapped[Book] = relationship(lazy="joined", innerjoin=True)
    student: Mapped[Student] = relationship()
