from sqlalchemy import func, select, update

from ...core.errors import invalid
from ...core.queries import get_or_404
from ...shared.crud import plain
from ...shared.refs import section_ref, student_ref
from ..people.models import Student
from .models import AcademicYear, Classroom, Enrollment, Subject, TeachingAssignment
from .schemas import ClassroomIn, EnrollmentIn, YearIn


def one_current_year(db, body: YearIn, item_id: int | None) -> None:
    if body.is_current:
        db.execute(
            update(AcademicYear)
            .where(AcademicYear.is_current, AcademicYear.id != (item_id or 0))
            .values(is_current=False)
        )


def classroom_row(classroom: Classroom, counts: dict[int, int]) -> dict:
    teacher = classroom.class_teacher
    return {
        "id": classroom.id,
        "name": classroom.name,
        "class_teacher_id": classroom.class_teacher_id,
        "class_teacher": teacher.user.full_name if teacher else None,
        "subject_ids": [s.id for s in classroom.subjects],
        "subjects": [s.name for s in classroom.subjects],
        "sections": [
            {"id": s.id, "name": s.name, "students": counts.get(s.id, 0)}
            for s in classroom.sections
        ],
    }


def section_counts(db) -> dict[int, int]:
    return dict(
        db.execute(
            select(Enrollment.section_id, func.count())
            .join(AcademicYear, AcademicYear.id == Enrollment.year_id)
            .where(AcademicYear.is_current)
            .group_by(Enrollment.section_id)
        )
        .tuples()
        .all()
    )


def apply_classroom(db, classroom: Classroom, body: ClassroomIn) -> None:
    subjects = list(db.scalars(select(Subject).where(Subject.id.in_(body.subject_ids))))
    if len(subjects) != len(set(body.subject_ids)):
        raise invalid(subject_ids="A selected subject no longer exists.")
    classroom.name = body.name
    classroom.class_teacher_id = body.class_teacher_id
    classroom.subjects = subjects


def enrollment_row(e: Enrollment) -> dict:
    return {
        "id": e.id,
        "student": student_ref(e.student),
        "student_id": e.student_id,
        "year_id": e.year_id,
        "year": e.year.name,
        "section_id": e.section_id,
        "section": section_ref(e.section),
        "roll_number": e.roll_number,
    }


def check_enrollment(db, body: EnrollmentIn, item_id: int | None) -> None:
    student = get_or_404(db, Student, body.student_id)
    if item_id is None and not student.user.is_active:
        raise invalid(student_id="This student's account is inactive.")


def assignment_row(a: TeachingAssignment) -> dict:
    return plain(a) | {
        "teacher": a.teacher.user.full_name,
        "year": a.year.name,
        "section": section_ref(a.section),
        "subject": a.subject.name,
    }
