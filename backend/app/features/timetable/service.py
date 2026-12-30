from sqlalchemy import or_, select, text

from ...core.errors import invalid
from ...shared.crud import plain
from ...shared.refs import section_ref
from .models import Day, TimetableEntry
from .schemas import TimetableIn

DAYS = list(Day)


def entry_row(entry: TimetableEntry) -> dict:
    return plain(entry) | {
        "start_time": entry.start_time.strftime("%H:%M"),
        "end_time": entry.end_time.strftime("%H:%M"),
        "section": section_ref(entry.section),
        "subject": entry.subject.name,
        "teacher": entry.teacher.user.full_name,
    }


def in_order(entries) -> list[dict]:
    ordered = sorted(entries, key=lambda e: (DAYS.index(e.day), e.start_time))
    return [entry_row(e) for e in ordered]


def check_clash(db, body: TimetableIn, item_id: int | None) -> None:
    # Checks and saves for one year happen one at a time, so clashes cannot slip through.
    db.execute(text("SELECT pg_advisory_xact_lock(7101, :year)"), {"year": body.year_id % 2**31})
    clashes = db.scalars(
        select(TimetableEntry).where(
            TimetableEntry.id != (item_id or 0),
            TimetableEntry.year_id == body.year_id,
            TimetableEntry.day == body.day,
            TimetableEntry.start_time < body.end_time,
            TimetableEntry.end_time > body.start_time,
            or_(
                TimetableEntry.section_id == body.section_id,
                TimetableEntry.teacher_id == body.teacher_id,
            ),
        )
    )
    for e in clashes:
        when = f"{e.start_time:%H:%M} to {e.end_time:%H:%M}"
        if e.section_id == body.section_id:
            raise invalid(start_time=f"{e.section.label} already has {e.subject.name} from {when}.")
        raise invalid(
            teacher_id=f"{e.teacher.user.full_name} is teaching {e.section.label} from {when}."
        )
