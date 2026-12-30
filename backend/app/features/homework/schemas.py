from decimal import Decimal
from typing import Annotated

from pydantic import Field

from ...core.schemas import Id, Input, LongText, SaneDate


class HomeworkIn(Input):
    year_id: Id
    section_id: Id
    subject_id: Id
    title: str = Field(min_length=1, max_length=200)
    instructions: LongText = ""
    due_date: SaneDate
    max_marks: int | None = Field(None, gt=0, le=1000)


class ReviewIn(Input):
    marks: Annotated[Decimal, Field(ge=0, max_digits=6, decimal_places=2)] | None = None
    feedback: str = Field("", max_length=2000)
