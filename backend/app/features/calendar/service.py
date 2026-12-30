from datetime import date

from sqlalchemy import select

from .models import CalendarEvent, EventKind


def holiday_on(db, day: date) -> str | None:
    return db.scalar(
        select(CalendarEvent.title).where(
            CalendarEvent.kind == EventKind.HOLIDAY,
            CalendarEvent.start_date <= day,
            CalendarEvent.end_date >= day,
        )
    )
