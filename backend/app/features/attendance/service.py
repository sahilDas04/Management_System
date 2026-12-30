import calendar
from collections import Counter, defaultdict
from datetime import date

from sqlalchemy import func, or_, select
from sqlalchemy.orm import selectinload

from ...core.clock import today
from ...core.errors import invalid
from ...shared.refs import section_ref, student_ref
from ..academics.models import AcademicYear, Classroom, Enrollment, Section
from ..auth.models import Role, User
from ..calendar.models import CalendarEvent, EventKind
from ..people.access import enrollment_scope, leads_class
from ..people.models import Student
from .models import Attendance, AttendanceStatus, LeaveRequest, LeaveStatus


def percentage(counts: dict) -> float | None:
    """Present and late count as attended; approved leave stays in the denominator."""
    total = sum(counts.values())
    if not total:
        return None
    attended = counts.get(AttendanceStatus.PRESENT, 0) + counts.get(AttendanceStatus.LATE, 0)
    return round(attended * 100 / total, 1)


def summary(counts: dict) -> dict:
    return {s.value.lower(): counts.get(s, 0) for s in AttendanceStatus} | {
        "total": sum(counts.values()),
        "percentage": percentage(counts),
    }


def class_list(db, year_id: int, section_id: int, with_records_on: date | None = None):
    """Active students in roll order, plus anyone since deactivated who has a record that day."""
    keep = User.is_active
    if with_records_on:
        keep = or_(
            keep,
            select(Attendance.id)
            .where(Attendance.enrollment_id == Enrollment.id, Attendance.date == with_records_on)
            .exists(),
        )
    return db.scalars(
        select(Enrollment)
        .join(Enrollment.student)
        .join(Student.user)
        .where(Enrollment.year_id == year_id, Enrollment.section_id == section_id, keep)
        .options(selectinload(Enrollment.student))
        .order_by(Enrollment.roll_number)
    ).all()


def on_leave(db, enrollment_ids: list[int], day: date) -> set[int]:
    return set(
        db.scalars(
            select(LeaveRequest.enrollment_id).where(
                LeaveRequest.enrollment_id.in_(enrollment_ids),
                LeaveRequest.status == LeaveStatus.APPROVED,
                LeaveRequest.start_date <= day,
                LeaveRequest.end_date >= day,
            )
        )
    )


def month_data(db, year_id: int, section_id: int, month: str) -> dict:
    try:
        year_number, month_number = (int(p) for p in month.split("-"))
        last = calendar.monthrange(year_number, month_number)[1]
        first, end = date(year_number, month_number, 1), date(year_number, month_number, last)
    except ValueError as error:
        raise invalid(month="Choose a month.") from error
    enrollments = db.scalars(
        select(Enrollment)
        .where(Enrollment.year_id == year_id, Enrollment.section_id == section_id)
        .options(selectinload(Enrollment.student))
        .order_by(Enrollment.roll_number)
    ).all()
    days: dict[int, dict[int, AttendanceStatus]] = defaultdict(dict)
    for record in db.scalars(
        select(Attendance).where(
            Attendance.enrollment_id.in_([e.id for e in enrollments]),
            Attendance.date.between(first, end),
        )
    ):
        days[record.enrollment_id][record.date.day] = record.status
    holidays = {}
    for event in db.scalars(
        select(CalendarEvent).where(
            CalendarEvent.kind == EventKind.HOLIDAY,
            CalendarEvent.start_date <= end,
            CalendarEvent.end_date >= first,
        )
    ):
        for number in range(1, last + 1):
            if event.start_date <= first.replace(day=number) <= event.end_date:
                holidays[number] = event.title
    return {
        "month": month,
        "days": last,
        "first_weekday": first.weekday(),
        "holidays": holidays,
        "rows": [
            {
                "enrollment_id": e.id,
                "roll_number": e.roll_number,
                "student": student_ref(e.student),
                "days": days[e.id],
                "summary": summary(Counter(days[e.id].values())),
            }
            for e in enrollments
            if e.student.user.is_active or days[e.id]
        ],
    }


def today_by_section(db, user: User) -> list[dict]:
    """One line per class for today: how many are in, and whether it has been taken."""
    counts = db.execute(
        select(Enrollment.section_id, Attendance.status, func.count())
        .join(AcademicYear, AcademicYear.id == Enrollment.year_id)
        .join(Student, Student.id == Enrollment.student_id)
        .join(User, User.id == Student.user_id)
        .outerjoin(
            Attendance,
            (Attendance.enrollment_id == Enrollment.id) & (Attendance.date == today()),
        )
        .where(AcademicYear.is_current, User.is_active, enrollment_scope(user))
        .group_by(Enrollment.section_id, Attendance.status)
    ).all()
    grouped: dict[int, dict] = defaultdict(dict)
    for section_id, status, count in counts:
        grouped[section_id][status] = count
    sections = db.scalars(
        select(Section)
        .join(Section.classroom)
        .where(Section.id.in_(grouped))
        .order_by(Classroom.name, Section.name)
    )
    result = []
    for section in sections:
        found = grouped[section.id]
        unmarked = found.pop(None, 0)
        result.append(
            {
                "section": section_ref(section),
                "marked": bool(found),
                "students": unmarked + sum(found.values()),
                "summary": summary(found),
            }
        )
    return result


def leave_row(r: LeaveRequest) -> dict:
    return {
        "id": r.id,
        "student": student_ref(r.enrollment.student),
        "section": section_ref(r.enrollment.section),
        "start_date": r.start_date,
        "end_date": r.end_date,
        "reason": r.reason,
        "status": r.status,
        "requested_by": r.requested_by.full_name if r.requested_by else None,
        "decided_by": r.decided_by.full_name if r.decided_by else None,
        "decision_note": r.decision_note,
        "created_at": r.created_at,
    }


def leave_query(user: User):
    """Admins see all; teachers those of the class they lead; families their own."""
    query = (
        select(LeaveRequest)
        .join(LeaveRequest.enrollment)
        .options(selectinload(LeaveRequest.enrollment).selectinload(Enrollment.student))
    )
    if user.role == Role.TEACHER:
        return query.where(leads_class(user, Enrollment.section_id))
    return query.where(enrollment_scope(user))
