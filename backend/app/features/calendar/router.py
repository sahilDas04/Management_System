from datetime import timedelta

from fastapi import APIRouter
from sqlalchemy import select

from ...core.db import DB
from ...core.errors import invalid
from ...core.schemas import SaneDate
from ...shared.crud import add_crud, plain
from ..auth.deps import CurrentUser
from ..exams.models import Exam
from ..exams.service import exam_row, visible_exams
from .models import CalendarEvent
from .schemas import EventIn

router = APIRouter(tags=["calendar"])


add_crud(
    router, "/events", CalendarEvent, EventIn,
    lambda: select(CalendarEvent).order_by(CalendarEvent.start_date),
)  # fmt: skip


@router.get("/calendar")
def school_calendar(start: SaneDate, end: SaneDate, db: DB, user: CurrentUser):
    if end < start or end - start > timedelta(days=400):
        raise invalid(end="Choose a range of up to a year.")
    events = db.scalars(
        select(CalendarEvent)
        .where(CalendarEvent.start_date <= end, CalendarEvent.end_date >= start)
        .order_by(CalendarEvent.start_date)
    )
    exams = db.scalars(
        visible_exams(user)
        .where(Exam.start_date <= end, Exam.end_date >= start)
        .order_by(Exam.start_date)
    )
    items = [plain(e) for e in events]
    items += [
        {
            "id": e["id"], "title": e["name"], "kind": "EXAM", "start_date": e["start_date"],
            "end_date": e["end_date"], "description": "",
        }
        for e in map(exam_row, exams)
    ]  # fmt: skip
    return sorted(items, key=lambda i: i["start_date"])
