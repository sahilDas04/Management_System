"""Dashboard, early warning, search and change history."""

from typing import Annotated

from fastapi import APIRouter, Query
from sqlalchemy import func, or_, select

from ...core.clock import today
from ...core.db import DB
from ...core.queries import Page, contains
from ...shared.crud import plain
from ...shared.models import AuditLog
from ...shared.refs import student_ref
from ..academics.models import AcademicYear
from ..attendance.models import LeaveRequest, LeaveStatus
from ..attendance.service import leave_query, today_by_section
from ..auth.deps import Admin, CurrentUser, Staff
from ..auth.models import Role, User
from ..calendar.models import CalendarEvent
from ..calendar.service import holiday_on
from ..library.models import Book
from ..notices.models import Notice
from ..notices.service import live_notices, notice_row
from ..people.access import own_student_ids, student_scope
from ..people.models import Student, Teacher
from .insights import at_risk
from .service import admin_part, attendance_trend, child_part, teacher_part

router = APIRouter(tags=["overview"])


@router.get("/dashboard")
def dashboard(db: DB, user: CurrentUser):
    year = db.scalar(select(AcademicYear).where(AcademicYear.is_current))
    notices = db.scalars(
        live_notices(user).order_by(Notice.publish_date.desc(), Notice.id.desc()).limit(4)
    )
    events = db.scalars(
        select(CalendarEvent)
        .where(CalendarEvent.end_date >= today())
        .order_by(CalendarEvent.start_date)
        .limit(5)
    )
    data = {
        "today": today(),
        "year": plain(year) if year else None,
        "holiday": holiday_on(db, today()),
        "notices": [notice_row(n, user) for n in notices],
        "events": [plain(e) for e in events],
    }
    if user.role in (Role.ADMIN, Role.TEACHER):
        risks = at_risk(db, user)
        data |= {
            "register": today_by_section(db, user),
            "trend": attendance_trend(db, user),
            "pending_leave": db.scalar(
                select(func.count()).select_from(
                    leave_query(user)
                    .where(LeaveRequest.status == LeaveStatus.PENDING)
                    .with_only_columns(LeaveRequest.id)
                    .subquery()
                )
            ),
            "at_risk": {"total": len(risks), "top": risks[:5]},
        }
        data |= admin_part(db, user) if user.role == Role.ADMIN else teacher_part(db, user)
    else:
        students = db.scalars(
            select(Student).where(Student.id.in_(own_student_ids(user))).order_by(Student.id)
        ).all()
        data["students"] = [child_part(db, s) for s in students]
    return data


@router.get("/insights/at-risk")
def early_warning(db: DB, user: Staff):
    return at_risk(db, user)


@router.get("/search")
def search(q: Annotated[str, Query(min_length=2, max_length=100)], db: DB, user: CurrentUser):
    full_name = func.concat(User.first_name, " ", User.last_name)
    people = or_(contains(full_name, q), contains(User.username, q))
    result = {"students": [], "teachers": [], "books": []}
    if user.role in (Role.ADMIN, Role.TEACHER):
        students = db.scalars(
            select(Student)
            .join(Student.user)
            .where(student_scope(user), or_(people, contains(Student.admission_number, q)))
            .order_by(User.first_name, Student.id)
            .limit(8)
        )
        for s in students:
            current = s.current_enrollment
            result["students"].append(
                student_ref(s) | {"section": current.section.label if current else None}
            )
    if user.role == Role.ADMIN:
        teachers = db.scalars(
            select(Teacher)
            .join(Teacher.user)
            .where(or_(people, contains(Teacher.employee_id, q)))
            .order_by(User.first_name, Teacher.id)
            .limit(5)
        )
        result["teachers"] = [
            {"id": t.id, "name": t.user.full_name, "employee_id": t.employee_id} for t in teachers
        ]
    books = db.scalars(
        select(Book).where(or_(contains(Book.title, q), contains(Book.author, q))).limit(5)
    )
    result["books"] = [{"id": b.id, "title": b.title, "author": b.author} for b in books]
    return result


@router.get("/audit")
def audit_log(
    db: DB, _: Admin, page: Page, entity: Annotated[str, Query(max_length=50)] = "",
    q: Annotated[str, Query(max_length=100)] = "",
):  # fmt: skip
    query = select(AuditLog)
    if entity:
        query = query.where(AuditLog.entity == entity)
    if q:
        query = query.where(contains(AuditLog.actor_name, q))
    return page.run(db, query.order_by(AuditLog.id.desc()), plain)
