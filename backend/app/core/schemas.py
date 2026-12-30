"""Field types and base classes for request bodies."""

from datetime import date
from decimal import Decimal
from typing import Annotated

from pydantic import AfterValidator, BaseModel, ConfigDict, EmailStr, Field, model_validator


class Input(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")


def _sane_date(value: date) -> date:
    if not 1900 <= value.year <= 2200:
        raise ValueError("Enter a valid date.")
    return value


def _phone(value: str) -> str:
    if value and not all(c.isdigit() or c in "+-() ." for c in value):
        raise ValueError("Use digits, spaces and + - ( ) only.")
    return value


def _username(value: str) -> str:
    if not all(c.isalnum() or c in "@.+-_" for c in value):
        raise ValueError("Use letters, numbers and @ . + - _ only.")
    return value


SaneDate = Annotated[date, AfterValidator(_sane_date)]
Phone = Annotated[str, Field(max_length=20), AfterValidator(_phone)]
Username = Annotated[str, Field(min_length=3, max_length=150), AfterValidator(_username)]
Password = Annotated[str, Field(max_length=200)]
Email = EmailStr | Annotated[str, Field(max_length=0)]
Name = Annotated[str, Field(min_length=1, max_length=150)]
Id = Annotated[int, Field(gt=0, lt=2**63)]
Money = Annotated[Decimal, Field(ge=0, max_digits=10, decimal_places=2)]
PositiveMoney = Annotated[Decimal, Field(gt=0, max_digits=10, decimal_places=2)]
LongText = Annotated[str, Field(max_length=10_000)]


class DateRange(Input):
    start_date: SaneDate
    end_date: SaneDate

    @model_validator(mode="after")
    def ordered(self):
        if self.end_date < self.start_date:
            raise ValueError("The end date cannot be before the start date.")
        return self
