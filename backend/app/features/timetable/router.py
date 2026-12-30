from fastapi import APIRouter
from sqlalchemy import select

from ...core.db import DB
from ...shared.crud import add_crud
from ..academics.models import AcademicYear
from ..auth.deps import Admin, CurrentUser
from ..auth.models import Role
from ..people.access import visible_student
from ..people.models import Teacher
from .models import TimetableEntry
from .schemas import TimetableIn
from .service import check_clash, entry_row, in_order

router = APIRouter(tags=["timetable"])


@router.get("/timetable/mine")
def my_timetable(db: DB, user: CurrentUser):
    if user.role != Role.TEACHER:
        return []
    return in_order(
        db.scalars(
            select(TimetableEntry)
            .join(Teacher, Teacher.id == TimetableEntry.teacher_id)
            .join(AcademicYear, AcademicYear.id == TimetableEntry.year_id)
            .where(Teacher.user_id == user.id, AcademicYear.is_current)
        )
    )


@router.get("/timetable/section")
def section_timetable(year_id: int, section_id: int, db: DB, _: Admin):
    return in_order(
        db.scalars(
            select(TimetableEntry).where(
                TimetableEntry.year_id == year_id, TimetableEntry.section_id == section_id
            )
        )
    )


@router.get("/students/{student_id}/timetable")
def student_timetable(student_id: int, db: DB, user: CurrentUser):
    enrollment = visible_student(db, user, student_id).current_enrollment
    if not enrollment:
        return []
    return in_order(
        db.scalars(
            select(TimetableEntry).where(
                TimetableEntry.year_id == enrollment.year_id,
                TimetableEntry.section_id == enrollment.section_id,
            )
        )
    )


add_crud(
    router, "/timetable", TimetableEntry, TimetableIn,
    lambda: select(TimetableEntry), entry_row, before_save=check_clash,
)  # fmt: skip
