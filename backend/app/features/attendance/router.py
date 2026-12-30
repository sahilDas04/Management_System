from collections import Counter
from typing import Annotated

from fastapi import APIRouter, Query
from sqlalchemy import func, select, update
from sqlalchemy.dialects.postgresql import insert

from ...core.clock import today
from ...core.db import DB
from ...core.errors import Problem, forbidden, invalid, not_found
from ...core.queries import Page, get_or_404
from ...core.schemas import SaneDate
from ...shared.files import csv_response
from ...shared.models import AuditLog
from ...shared.refs import student_ref
from ..auth.deps import CurrentUser, Family, Staff
from ..calendar.service import holiday_on
from ..people.access import own_student_ids, require_section, visible_student
from ..people.models import Student
from .models import Attendance, AttendanceStatus, LeaveRequest, LeaveStatus
from .schemas import DecisionIn, LeaveIn, RegisterIn
from .service import class_list, leave_query, leave_row, month_data, on_leave, summary

router = APIRouter(tags=["attendance"])


@router.get("/attendance/register")
def get_register(
    db: DB, user: Staff, year_id: int, section_id: int,
    day: Annotated[SaneDate | None, Query(alias="date")] = None,
):  # fmt: skip
    require_section(db, user, year_id, section_id)
    day = day or today()
    enrollments = class_list(db, year_id, section_id, with_records_on=day)
    ids = [e.id for e in enrollments]
    records = {
        r.enrollment_id: r
        for r in db.scalars(
            select(Attendance).where(Attendance.enrollment_id.in_(ids), Attendance.date == day)
        )
    }
    leave = on_leave(db, ids, day)
    return {
        "date": day,
        "marked": bool(records),
        "holiday": holiday_on(db, day),
        "rows": [
            {
                "enrollment_id": e.id,
                "roll_number": e.roll_number,
                "student": student_ref(e.student),
                "status": records[e.id].status if e.id in records else None,
                "remarks": records[e.id].remarks if e.id in records else "",
                "approved_leave": e.id in leave,
            }
            for e in enrollments
        ],
    }


@router.put("/attendance/register")
def save_register(body: RegisterIn, db: DB, user: Staff):
    require_section(db, user, body.year_id, body.section_id)
    if body.date > today():
        raise invalid(date="Attendance cannot be marked for a future date.")
    allowed = {
        e.id for e in class_list(db, body.year_id, body.section_id, with_records_on=body.date)
    }
    rows = {r.enrollment_id: r for r in body.rows}
    if len(rows) != len(body.rows) or not rows.keys() <= allowed:
        raise Problem("The class list has changed. Reload the register and try again.", 409)

    before = {
        r.enrollment_id: r.status
        for r in db.scalars(
            select(Attendance)
            .where(Attendance.enrollment_id.in_(rows), Attendance.date == body.date)
            .with_for_update()
        )
    }
    statement = insert(Attendance).values(
        [
            {
                "enrollment_id": r.enrollment_id,
                "date": body.date,
                "status": r.status,
                "remarks": r.remarks,
                "marked_by_id": user.id,
            }
            for r in rows.values()
        ]
    )
    # Two people saving the same register at once must not collide.
    db.execute(
        statement.on_conflict_do_update(
            constraint="uq_attendance_day",
            set_={
                "status": statement.excluded.status,
                "remarks": statement.excluded.remarks,
                "marked_by_id": statement.excluded.marked_by_id,
                "updated_at": func.now(),
            },
        )
    )
    changes = {
        str(i): [before[i].value, r.status.value]
        for i, r in rows.items()
        if i in before and before[i] != r.status
    }
    if changes:
        db.add(
            AuditLog(
                actor_id=user.id, actor_name=user.full_name, action="updated",
                entity="attendance", entity_id=str(body.section_id),
                changes={"date": str(body.date), "by_enrollment": changes},
            )
        )  # fmt: skip
    db.commit()
    return {"saved": len(rows)}


Month = Annotated[str, Query(pattern=r"^(19|20|21)\d\d-\d\d$")]


@router.get("/attendance/month")
def month_register(db: DB, user: Staff, year_id: int, section_id: int, month: Month):
    require_section(db, user, year_id, section_id)
    return month_data(db, year_id, section_id, month)


@router.get("/attendance/month/export")
def export_month(db: DB, user: Staff, year_id: int, section_id: int, month: Month):
    require_section(db, user, year_id, section_id)
    data = month_data(db, year_id, section_id, month)
    codes = {"PRESENT": "P", "ABSENT": "A", "LATE": "L", "LEAVE": "V"}
    numbers = range(1, data["days"] + 1)
    header = ["Roll", "Admission number", "Student", *map(str, numbers)]
    header += ["Present", "Absent", "Late", "Leave", "Percentage"]
    rows = (
        [r["roll_number"], r["student"]["admission_number"], r["student"]["name"]]
        + [codes.get(r["days"].get(n), "") for n in numbers]
        + [r["summary"][k] for k in ("present", "absent", "late", "leave", "percentage")]
        for r in data["rows"]
    )
    return csv_response(f"attendance-{month}.csv", header, rows)


@router.get("/students/{student_id}/attendance")
def student_attendance(student_id: int, db: DB, user: CurrentUser, year_id: int | None = None):
    student = visible_student(db, user, student_id)
    enrollment = student.current_enrollment
    if year_id:
        enrollment = next((e for e in student.enrollments if e.year_id == year_id), None)
    if not enrollment:
        return {"year": None, "summary": summary({}), "records": []}
    records = db.scalars(
        select(Attendance)
        .where(Attendance.enrollment_id == enrollment.id)
        .order_by(Attendance.date.desc())
    ).all()
    return {
        "year": {
            "id": enrollment.year_id,
            "name": enrollment.year.name,
            "start_date": enrollment.year.start_date,
            "end_date": enrollment.year.end_date,
        },
        "summary": summary(Counter(r.status for r in records)),
        "records": [{"date": r.date, "status": r.status, "remarks": r.remarks} for r in records],
    }


@router.get("/leave")
def list_leave(db: DB, user: CurrentUser, page: Page, status: LeaveStatus | None = None):
    query = leave_query(user)
    if status:
        query = query.where(LeaveRequest.status == status)
    return page.run(db, query.order_by(LeaveRequest.id.desc()), leave_row)


@router.post("/leave", status_code=201)
def request_leave(body: LeaveIn, db: DB, user: Family):
    if (body.end_date - body.start_date).days > 60:
        raise invalid(end_date="Ask the office about absences longer than 60 days.")
    student = db.scalar(
        select(Student)
        .where(Student.id == body.student_id, Student.id.in_(own_student_ids(user)))
        .with_for_update(of=Student)
    )
    if not student:
        raise not_found("Student")
    enrollment = student.current_enrollment
    if not enrollment:
        raise Problem("This student is not enrolled in a class yet.")
    clash = db.scalar(
        select(LeaveRequest.id).where(
            LeaveRequest.enrollment_id == enrollment.id,
            LeaveRequest.status.in_([LeaveStatus.PENDING, LeaveStatus.APPROVED]),
            LeaveRequest.start_date <= body.end_date,
            LeaveRequest.end_date >= body.start_date,
        )
    )
    if clash:
        raise invalid(start_date="There is already a request covering some of these days.")
    leave = LeaveRequest(
        enrollment_id=enrollment.id, start_date=body.start_date, end_date=body.end_date,
        reason=body.reason, requested_by_id=user.id,
    )  # fmt: skip
    db.add(leave)
    db.commit()
    db.refresh(leave)
    return leave_row(leave)


@router.post("/leave/{leave_id}/decision")
def decide_leave(leave_id: int, body: DecisionIn, db: DB, user: Staff):
    leave = db.scalar(
        leave_query(user).where(LeaveRequest.id == leave_id).with_for_update(of=LeaveRequest)
    )
    if not leave:
        raise not_found("Leave request")
    if leave.status != LeaveStatus.PENDING:
        raise Problem("This request has already been dealt with.", 409)
    leave.status = LeaveStatus.APPROVED if body.approve else LeaveStatus.REJECTED
    leave.decided_by_id, leave.decision_note = user.id, body.note
    if body.approve:
        # Days already marked absent become leave; later days are pre-filled in the register.
        db.execute(
            update(Attendance)
            .where(
                Attendance.enrollment_id == leave.enrollment_id,
                Attendance.date.between(leave.start_date, leave.end_date),
                Attendance.status == AttendanceStatus.ABSENT,
            )
            .values(status=AttendanceStatus.LEAVE)
        )
    db.commit()
    db.refresh(leave)
    return leave_row(leave)


@router.post("/leave/{leave_id}/cancel")
def cancel_leave(leave_id: int, db: DB, user: Family):
    leave = get_or_404(db, LeaveRequest, leave_id, "Leave request", with_for_update=True)
    visible_student(db, user, leave.enrollment.student_id)
    if leave.status != LeaveStatus.PENDING:
        raise forbidden("Only a request that is still waiting can be cancelled.")
    leave.status = LeaveStatus.CANCELLED
    db.commit()
    return leave_row(leave)
