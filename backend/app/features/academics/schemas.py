from pydantic import Field

from ...core.schemas import DateRange, Id, Input


class YearIn(DateRange):
    name: str = Field(min_length=1, max_length=100)
    is_current: bool = False


class SubjectIn(Input):
    name: str = Field(min_length=1, max_length=100)
    code: str = Field(min_length=1, max_length=20)


class ClassroomIn(Input):
    name: str = Field(min_length=1, max_length=100)
    class_teacher_id: Id | None = None
    subject_ids: list[Id] = Field([], max_length=100)


class SectionIn(Input):
    classroom_id: Id
    name: str = Field(min_length=1, max_length=50)


class EnrollmentIn(Input):
    student_id: Id
    year_id: Id
    section_id: Id
    roll_number: int = Field(gt=0, le=100_000)


class PromoteIn(Input):
    from_year_id: Id
    from_section_id: Id
    to_year_id: Id
    to_section_id: Id


class AssignmentIn(Input):
    teacher_id: Id
    year_id: Id
    section_id: Id
    subject_id: Id
