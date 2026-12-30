from sqlalchemy import or_, select, true
from sqlalchemy.orm import selectinload

from ...core.errors import not_found
from ...core.queries import get_or_404
from ...shared.crud import plain
from ...shared.refs import section_ref
from ..academics.models import Enrollment
from ..auth.models import Role, User
from ..people.access import enrollment_scope, leads_class, require_section, teaches
from ..people.models import Student
from .models import Exam, ExamSubject, Mark
from .results import add_positions, exam_results


def paper_scope(user: User):
    """Papers this person may see. Needs Exam in the query."""
    if user.role == Role.ADMIN:
        return true()
    if user.role == Role.TEACHER:
        return or_(
            teaches(user, Exam.year_id, ExamSubject.section_id),
            leads_class(user, ExamSubject.section_id),
        )
    enrolled = (
        select(Enrollment.id)
        .where(
            Enrollment.year_id == Exam.year_id,
            Enrollment.section_id == ExamSubject.section_id,
            enrollment_scope(user),
        )
        .correlate(Exam, ExamSubject)
        .exists()
    )
    return Exam.is_published & enrolled


def visible_exams(user: User):
    query = select(Exam)
    if user.role != Role.ADMIN:
        query = query.where(
            Exam.id.in_(
                select(ExamSubject.exam_id)
                .join(Exam, Exam.id == ExamSubject.exam_id)
                .where(paper_scope(user))
            )
        )
    return query


def visible_exam(db, user: User, exam_id: int) -> Exam:
    exam = db.scalar(visible_exams(user).where(Exam.id == exam_id))
    if not exam:
        raise not_found("Exam")
    return exam


def exam_row(exam: Exam) -> dict:
    return plain(exam) | {"year": exam.year.name}


def paper_row(paper: ExamSubject, entered: int, enrolled: int, can_mark: bool) -> dict:
    return plain(paper) | {
        "section": section_ref(paper.section),
        "subject": paper.subject.name,
        "entered": entered,
        "enrolled": enrolled,
        "can_mark": can_mark,
    }


def paper_for_marking(db, user: User, paper_id: int) -> ExamSubject:
    paper = get_or_404(db, ExamSubject, paper_id, "Paper")
    require_section(db, user, paper.exam.year_id, paper.section_id, paper.subject_id)
    return paper


def candidates(db, paper: ExamSubject):
    has_mark = (
        select(Mark.id)
        .where(Mark.enrollment_id == Enrollment.id, Mark.exam_subject_id == paper.id)
        .exists()
    )
    return db.scalars(
        select(Enrollment)
        .join(Enrollment.student)
        .join(Student.user)
        .where(
            Enrollment.year_id == paper.exam.year_id,
            Enrollment.section_id == paper.section_id,
            or_(User.is_active, has_mark),
        )
        .options(selectinload(Enrollment.student))
        .order_by(Enrollment.roll_number)
    ).all()


def section_results(db, user: User, exam_id: int, section_id: int) -> list[dict]:
    exam = visible_exam(db, user, exam_id)
    require_section(db, user, exam.year_id, section_id)
    rows = exam_results(db, exam, section_id=section_id)
    add_positions(rows)
    return rows
