from collections import Counter
from datetime import date, timedelta

from sqlalchemy import func, select

from ...core.clock import today
from ...shared.refs import enrollment_ref, student_ref
from ..academics.models import AcademicYear, Classroom, Enrollment
from ..attendance.models import Attendance
from ..attendance.service import percentage, summary
from ..auth.models import User
from ..fees.models import Payment, StudentFee
from ..fees.service import PAID
from ..homework.models import Homework, HomeworkSubmission
from ..homework.service import staff_homework
from ..people.access import enrollment_scope
from ..people.models import Student, Teacher
from ..timetable.models import TimetableEntry
from ..timetable.service import DAYS, in_order


def attendance_trend(db, user: User, days: int = 14) -> list[dict]:
    rows = db.execute(
        select(Attendance.date, Attendance.status, func.count())
        .join(Enrollment, Enrollment.id == Attendance.enrollment_id)
        .where(Attendance.date > today() - timedelta(days=days), enrollment_scope(user))
        .group_by(Attendance.date, Attendance.status)
    )
    by_day: dict[date, dict] = {}
    for day, status, count in rows:
        by_day.setdefault(day, {})[status] = count
    return [
        {"date": day, "percentage": percentage(counts), "total": sum(counts.values())}
        for day, counts in sorted(by_day.items())
    ]


def lessons_today(db, *conditions) -> list[dict]:
    weekday = today().weekday()
    if weekday > 5:
        return []
    return in_order(
        db.scalars(
            select(TimetableEntry)
            .join(AcademicYear, AcademicYear.id == TimetableEntry.year_id)
            .where(AcademicYear.is_current, TimetableEntry.day == DAYS[weekday], *conditions)
        )
    )


def admin_part(db, user: User) -> dict:
    due, collected = db.execute(
        select(
            select(func.coalesce(func.sum(StudentFee.amount_due), 0)).scalar_subquery(),
            select(func.coalesce(func.sum(Payment.amount), 0)).scalar_subquery(),
        )
    ).one()
    overdue, overdue_amount = db.execute(
        select(func.count(), func.coalesce(func.sum(StudentFee.amount_due - PAID), 0)).where(
            PAID < StudentFee.amount_due, StudentFee.due_date < today()
        )
    ).one()
    first = today().replace(day=1)
    months = []
    for _ in range(6):
        months.append(first)
        first = (first - timedelta(days=1)).replace(day=1)
    bucket = func.date_trunc("month", Payment.payment_date)
    received = {
        moment.date(): amount
        for moment, amount in db.execute(
            select(bucket, func.sum(Payment.amount))
            .where(Payment.payment_date >= months[-1])
            .group_by(bucket)
        )
    }
    return {
        "counts": {
            "students": db.scalar(
                select(func.count()).select_from(Student).join(Student.user).where(User.is_active)
            ),
            "teachers": db.scalar(
                select(func.count()).select_from(Teacher).join(Teacher.user).where(User.is_active)
            ),
            "classes": db.scalar(select(func.count()).select_from(Classroom)),
        },
        "fees": {
            "billed": due,
            "collected": collected,
            "outstanding": due - collected,
            "overdue_count": overdue,
            "overdue_amount": overdue_amount,
            "months": [{"month": m, "amount": received.get(m, 0)} for m in reversed(months)],
        },
    }


def teacher_part(db, user: User) -> dict:
    waiting = staff_homework(user).with_only_columns(Homework.id)
    return {
        "lessons": lessons_today(
            db, TimetableEntry.teacher_id.in_(select(Teacher.id).where(Teacher.user_id == user.id))
        ),
        "to_review": db.scalar(
            select(func.count())
            .select_from(HomeworkSubmission)
            .where(
                HomeworkSubmission.homework_id.in_(waiting),
                HomeworkSubmission.reviewed_at.is_(None),
            )
        ),
    }


def child_part(db, student: Student) -> dict:
    enrollment = student.current_enrollment
    base = student_ref(student) | {"enrollment": None}
    if not enrollment:
        return base
    counts = Counter(
        dict(
            db.execute(
                select(Attendance.status, func.count())
                .where(Attendance.enrollment_id == enrollment.id)
                .group_by(Attendance.status)
            )
            .tuples()
            .all()
        )
    )
    homework = db.scalars(
        select(Homework)
        .where(
            Homework.year_id == enrollment.year_id,
            Homework.section_id == enrollment.section_id,
            Homework.due_date >= today() - timedelta(days=7),
            ~select(HomeworkSubmission.id)
            .where(
                HomeworkSubmission.homework_id == Homework.id,
                HomeworkSubmission.enrollment_id == enrollment.id,
            )
            .exists(),
        )
        .order_by(Homework.due_date)
        .limit(5)
    )
    owed = db.scalar(
        select(func.coalesce(func.sum(StudentFee.amount_due - PAID), 0))
        .join(Enrollment, Enrollment.id == StudentFee.enrollment_id)
        .where(Enrollment.student_id == student.id)
    )
    return base | {
        "enrollment": enrollment_ref(enrollment),
        "attendance": summary(counts),
        "homework": [
            {"id": h.id, "title": h.title, "subject": h.subject.name, "due_date": h.due_date}
            for h in homework
        ],
        "fees_owed": owed,
        "lessons": lessons_today(db, TimetableEntry.section_id == enrollment.section_id),
    }
