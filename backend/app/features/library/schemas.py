from pydantic import Field

from ...core.schemas import Id, Input, SaneDate


class BookIn(Input):
    title: str = Field(min_length=1, max_length=200)
    author: str = Field("", max_length=200)
    isbn: str = Field("", max_length=20)
    shelf: str = Field("", max_length=50)
    copies: int = Field(1, ge=0, le=10_000)


class LoanIn(Input):
    book_id: Id
    student_id: Id
    due_on: SaneDate
