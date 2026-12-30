from typing import Annotated, Literal

from fastapi import APIRouter, Query
from sqlalchemy import or_, select
from sqlalchemy.orm import selectinload

from ...core.clock import today
from ...core.db import DB
from ...core.errors import Problem, invalid
from ...core.queries import Page, contains, get_or_404
from ...shared.crud import plain
from ..auth.deps import Admin, CurrentUser
from ..people.access import visible_student
from ..people.models import Student
from .models import Book, BookLoan
from .schemas import BookIn, LoanIn
from .service import ON_LOAN, loan_row

router = APIRouter(tags=["library"])


@router.get("/books")
def list_books(db: DB, _: CurrentUser, page: Page, q: Annotated[str, Query(max_length=100)] = ""):
    query = select(Book)
    if q := q.strip():
        query = query.where(or_(*(contains(c, q) for c in (Book.title, Book.author, Book.isbn))))
    result = page.run(db, query.order_by(Book.title, Book.id), plain)
    ids = [b["id"] for b in result["items"]]
    loaned = dict(db.execute(select(Book.id, ON_LOAN).where(Book.id.in_(ids))).tuples().all())
    for book in result["items"]:
        book["available"] = max(book["copies"] - loaned.get(book["id"], 0), 0)
    return result


@router.post("/books", status_code=201)
def create_book(body: BookIn, db: DB, _: Admin):
    book = Book(**body.model_dump())
    db.add(book)
    db.commit()
    return plain(book)


@router.put("/books/{book_id}")
def update_book(book_id: int, body: BookIn, db: DB, _: Admin):
    book = get_or_404(db, Book, book_id, with_for_update=True)
    out = db.scalar(select(ON_LOAN).select_from(Book).where(Book.id == book_id))
    if body.copies < out:
        raise invalid(copies=f"{out} copies are on loan.")
    for key, value in body.model_dump().items():
        setattr(book, key, value)
    db.commit()
    return plain(book)


@router.delete("/books/{book_id}", status_code=204)
def delete_book(book_id: int, db: DB, _: Admin):
    db.delete(get_or_404(db, Book, book_id))
    db.commit()


@router.get("/loans")
def list_loans(db: DB, _: Admin, page: Page, status: Literal["out", "overdue", "returned"] = "out"):
    query = select(BookLoan).options(selectinload(BookLoan.student))
    if status == "returned":
        query = query.where(BookLoan.returned_on.is_not(None)).order_by(BookLoan.id.desc())
    else:
        query = query.where(BookLoan.returned_on.is_(None)).order_by(BookLoan.due_on, BookLoan.id)
        if status == "overdue":
            query = query.where(BookLoan.due_on < today())
    return page.run(db, query, loan_row)


@router.post("/loans", status_code=201)
def issue_book(body: LoanIn, db: DB, _: Admin):
    book = get_or_404(db, Book, body.book_id, with_for_update=True)
    student = get_or_404(db, Student, body.student_id)
    if not student.user.is_active:
        raise invalid(student_id="This student's account is inactive.")
    if body.due_on < today():
        raise invalid(due_on="Choose a return date from today onwards.")
    if db.scalar(select(ON_LOAN).select_from(Book).where(Book.id == book.id)) >= book.copies:
        raise invalid(book_id="Every copy of this book is on loan.")
    loan = BookLoan(**body.model_dump(), issued_on=today())
    db.add(loan)
    db.commit()
    return loan_row(loan)


@router.post("/loans/{loan_id}/return")
def return_book(loan_id: int, db: DB, _: Admin):
    loan = get_or_404(db, BookLoan, loan_id, "Loan")
    if loan.returned_on:
        raise Problem("This book has already been returned.", 409)
    loan.returned_on = today()
    db.commit()
    return loan_row(loan)


@router.get("/students/{student_id}/loans")
def student_loans(student_id: int, db: DB, user: CurrentUser):
    visible_student(db, user, student_id)
    loans = db.scalars(
        select(BookLoan)
        .where(BookLoan.student_id == student_id)
        .order_by(BookLoan.returned_on.is_not(None), BookLoan.due_on.desc())
        .limit(100)
    )
    return [loan_row(x) for x in loans]
