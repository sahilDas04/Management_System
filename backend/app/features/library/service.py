from sqlalchemy import func, select

from ...core.clock import today
from ...shared.crud import plain
from ...shared.refs import student_ref
from .models import Book, BookLoan

ON_LOAN = (
    select(func.count())
    .select_from(BookLoan)
    .where(BookLoan.book_id == Book.id, BookLoan.returned_on.is_(None))
    .correlate(Book)
    .scalar_subquery()
)


def loan_row(loan: BookLoan) -> dict:
    return plain(loan) | {
        "book": loan.book.title,
        "student": student_ref(loan.student),
        "overdue": loan.returned_on is None and loan.due_on < today(),
    }
