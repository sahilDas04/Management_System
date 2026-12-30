from datetime import time

from pydantic import model_validator

from ...core.schemas import Id, Input
from .models import Day


class TimetableIn(Input):
    year_id: Id
    section_id: Id
    subject_id: Id
    teacher_id: Id
    day: Day
    start_time: time
    end_time: time

    @model_validator(mode="after")
    def ordered(self):
        if self.start_time.tzinfo or self.end_time.tzinfo:
            raise ValueError("Enter plain clock times.")
        if self.end_time <= self.start_time:
            raise ValueError("The end time must be after the start time.")
        return self
