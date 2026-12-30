"""Early warning: which students need attention, and why."""

from collections import defaultdict
from datetime import timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from ...core.clock import today
from ...core.config import get_settings
from ...shared.refs import section_ref, student_ref
from ..academics.models import AcademicYear, Enrollment
from ..attendance.models import Attendance, AttendanceStatus
from ..auth.models import Role, User
from ..conduct.models import BehaviourKind, BehaviourNote
from ..exams.models import Exam, ExamSubject
from ..exams.results import exam_results
from ..fees.models import StudentFee
from ..fees.service import PAID
from ..homework.models import Homework, HomeworkSubmission
from ..people.access import enrollment_scope
from ..people.models import Student


def at_risk(db: Session, user: User) -> list[dict]:
    """Score every visible student of the current year against plain, explainable rules."""
    settings = get_settings()
    enrollments = db.scalars(
        select(Enrollment)
        .join(AcademicYear, AcademicYear.id == Enrollment.year_id)
        .join(Student, Student.id == Enrollment.student_id)
        .join(User, User.id == Student.user_id)
        .where(AcademicYear.is_current, User.is_active, enrollment_scope(user))
        .options(selectinload(Enrollment.student))
    ).all()
    if not enrollments:
        return []
    ids = [e.id for e in enrollments]
    reasons: dict[int, list[dict]] = defaultdict(list)

    def flag(enrollment_id: int, kind: str, text: str, weight: int) -> None:
        reasons[enrollment_id].append({"kind": kind, "text": text, "weight": weight})

    # Attendance so far this year
    attended = func.count().filter(
        Attendance.status.in_([AttendanceStatus.PRESENT, AttendanceStatus.LATE])
    )
    for enrollment_id, present, total in db.execute(
        select(Attendance.enrollment_id, attended, func.count())
        .where(Attendance.enrollment_id.in_(ids))
        .group_by(Attendance.enrollment_id)
    ):
        percent = present * 100 / total
        if total >= settings.risk_min_days and percent < settings.risk_attendance_percent:
            weight = 3 if percent < settings.risk_attendance_percent - 15 else 2
            flag(enrollment_id, "attendance", f"Attendance is {percent:.0f}%", weight)

    # Latest exam that has finished
    exam = db.scalar(
        select(Exam)
        .where(
            Exam.year_id == enrollments[0].year_id,
            Exam.end_date < today(),
            select(ExamSubject.id).where(ExamSubject.exam_id == Exam.id).exists(),
        )
        .order_by(Exam.end_date.desc(), Exam.id.desc())
        .limit(1)
    )
    if exam:
        visible = set(ids)
        for row in exam_results(db, exam):
            enrollment_id = row["enrollment"]["id"]
            if enrollment_id not in visible:
                continue
            failed = [s["subject"] for s in row["subjects"] if s["status"] == "Fail"]
            if failed:
                low = row["outcome"] != "Incomplete" and (
                    row["percentage"] < settings.risk_exam_percent
                )
                listed = ", ".join(failed[:3]) + (" and more" if len(failed) > 3 else "")
                flag(enrollment_id, "exam", f"Failed {listed} in {exam.name}", 3 if low else 2)

    # Homework not handed in over the last 30 days
    missing = db.execute(
        select(Enrollment.id, func.count())
        .join(
            Homework,
            (Homework.section_id == Enrollment.section_id)
            & (Homework.year_id == Enrollment.year_id),
        )
        .outerjoin(
            HomeworkSubmission,
            (HomeworkSubmission.homework_id == Homework.id)
            & (HomeworkSubmission.enrollment_id == Enrollment.id),
        )
        .where(
            Enrollment.id.in_(ids),
            Homework.due_date.between(today() - timedelta(days=30), today() - timedelta(days=1)),
            HomeworkSubmission.id.is_(None),
        )
        .group_by(Enrollment.id)
        .having(func.count() >= 3)
    )
    for enrollment_id, count in missing:
        flag(enrollment_id, "homework", f"{count} pieces of homework missing this month", 1)

    # Behaviour concerns over the last 60 days
    by_student = {e.student_id: e.id for e in enrollments}
    for student_id, count in db.execute(
        select(BehaviourNote.student_id, func.count())
        .where(
            BehaviourNote.student_id.in_(by_student),
            BehaviourNote.kind == BehaviourKind.CONCERN,
            BehaviourNote.date >= today() - timedelta(days=60),
        )
        .group_by(BehaviourNote.student_id)
        .having(func.count() >= 2)
    ):
        flag(by_student[student_id], "behaviour", f"{count} behaviour concerns recently", 1)

    # Overdue fees are for the office only
    if user.role == Role.ADMIN:
        for enrollment_id, count in db.execute(
            select(StudentFee.enrollment_id, func.count())
            .where(
                StudentFee.enrollment_id.in_(ids),
                StudentFee.due_date < today() - timedelta(days=30),
                PAID < StudentFee.amount_due,
            )
            .group_by(StudentFee.enrollment_id)
        ):
            flag(enrollment_id, "fees", f"{count} fees over a month late" if count > 1
                 else "A fee is over a month late", 1)  # fmt: skip

    result = []
    for e in enrollments:
        if found := reasons.get(e.id):
            score = sum(r["weight"] for r in found)
            result.append(
                {
                    "student": student_ref(e.student),
                    "section": section_ref(e.section),
                    "score": score,
                    "level": "high" if score >= 4 else "watch",
                    "reasons": found,
                }
            )
    return sorted(result, key=lambda r: (-r["score"], r["student"]["name"]))
