from sqlalchemy import select

from ...core.errors import not_found
from ...shared.crud import plain
from ...shared.refs import section_ref
from ..auth.models import Role, User
from ..people.access import teaches
from .models import Homework, HomeworkSubmission


def staff_homework(user: User):
    query = select(Homework)
    if user.role == Role.ADMIN:
        return query
    return query.where(teaches(user, Homework.year_id, Homework.section_id, Homework.subject_id))


def homework_row(h: Homework) -> dict:
    return plain(h) | {
        "section": section_ref(h.section),
        "subject": h.subject.name,
        "created_by": h.created_by.full_name if h.created_by else None,
    }


def submission_row(s: HomeworkSubmission | None, h: Homework) -> dict | None:
    if not s:
        return None
    return {
        "id": s.id,
        "answer": s.answer,
        "file": {"name": s.file.filename, "size": s.file.size} if s.file else None,
        "submitted_at": s.submitted_at,
        "late": s.submitted_at.date() > h.due_date,
        "marks": s.marks,
        "feedback": s.feedback,
        "reviewed_at": s.reviewed_at,
    }


def own_homework(db, user: User, homework_id: int) -> Homework:
    homework = db.scalar(staff_homework(user).where(Homework.id == homework_id))
    if not homework:
        raise not_found("Homework")
    return homework
