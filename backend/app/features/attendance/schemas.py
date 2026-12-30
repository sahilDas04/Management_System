from pydantic import Field

from ...core.schemas import DateRange, Id, Input, SaneDate
from .models import AttendanceStatus


class RegisterRow(Input):
    enrollment_id: Id
    status: AttendanceStatus
    remarks: str = Field("", max_length=200)


class RegisterIn(Input):
    year_id: Id
    section_id: Id
    date: SaneDate
    rows: list[RegisterRow] = Field(min_length=1, max_length=500)


class LeaveIn(DateRange):
    student_id: Id
    reason: str = Field(min_length=3, max_length=500)


class DecisionIn(Input):
    approve: bool
    note: str = Field("", max_length=300)
