from decimal import Decimal
from typing import Annotated

from pydantic import Field, model_validator

from ...core.schemas import DateRange, Id, Input


class ExamIn(DateRange):
    name: str = Field(min_length=1, max_length=150)
    year_id: Id
    is_published: bool = False


class ExamSubjectIn(Input):
    section_id: Id
    subject_id: Id
    max_marks: int = Field(100, gt=0, le=9999)
    pass_marks: int = Field(40, ge=0, le=9999)

    @model_validator(mode="after")
    def pass_below_max(self):
        if self.pass_marks > self.max_marks:
            raise ValueError("Pass marks cannot exceed the maximum marks.")
        return self


class MarkRow(Input):
    enrollment_id: Id
    marks: Annotated[Decimal, Field(ge=0, max_digits=6, decimal_places=2)] | None = None
    is_absent: bool = False


class MarksIn(Input):
    rows: list[MarkRow] = Field(min_length=1, max_length=500)


class GradeScaleIn(Input):
    name: str = Field(min_length=1, max_length=50)
    grade: str = Field(min_length=1, max_length=5)
    min_percentage: Decimal = Field(ge=0, le=100, decimal_places=2)
    max_percentage: Decimal = Field(ge=0, le=100, decimal_places=2)
    grade_point: Decimal | None = Field(None, ge=0, le=10, decimal_places=2)

    @model_validator(mode="after")
    def ordered(self):
        if self.max_percentage < self.min_percentage:
            raise ValueError("The maximum cannot be below the minimum.")
        return self
