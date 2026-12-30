"""Who may see what. Every query for a person's data goes through one of these scopes."""

from sqlalchemy import and_, exists, false, or_, select, true
from sqlalchemy.orm import Session, aliased

from ...core.errors import forbidden, not_found
from ..academics.models import Classroom, Enrollment, Section, TeachingAssignment
from ..auth.models import Role, User
from .models import Guardianship, Student, Teacher

# Aliases keep these conditions self-contained whatever tables the outer query uses.
_Teacher, _Section, _Classroom = aliased(Teacher), aliased(Section), aliased(Classroom)
_Assignment, _Enrollment = aliased(TeachingAssignment), aliased(Enrollment)


def teaches(user: User, year_id, section_id, subject_id=None):
    """SQL condition: this teacher is assigned to the given year and section."""
    clauses = [
        _Assignment.teacher_id == _Teacher.id,
        _Teacher.user_id == user.id,
        _Assignment.year_id == year_id,
        _Assignment.section_id == section_id,
    ]
    if subject_id is not None:
        clauses.append(_Assignment.subject_id == subject_id)
    return exists().where(and_(*clauses))


def leads_class(user: User, section_id):
    """SQL condition: this teacher is the class teacher for the section's class."""
    return exists().where(
        _Section.id == section_id,
        _Classroom.id == _Section.classroom_id,
        _Teacher.id == _Classroom.class_teacher_id,
        _Teacher.user_id == user.id,
    )


def enrollment_scope(user: User, rows=Enrollment):
    """SQL condition limiting Enrollment rows to the ones this user may see."""
    if user.role == Role.ADMIN:
        return true()
    if user.role == Role.TEACHER:
        return or_(teaches(user, rows.year_id, rows.section_id), leads_class(user, rows.section_id))
    return rows.student_id.in_(own_student_ids(user))


def own_student_ids(user: User):
    if user.role == Role.STUDENT:
        return select(Student.id).where(Student.user_id == user.id)
    if user.role == Role.PARENT:
        return select(Guardianship.student_id).where(Guardianship.user_id == user.id)
    return select(Student.id).where(false())


def student_scope(user: User):
    if user.role == Role.ADMIN:
        return true()
    if user.role == Role.TEACHER:
        return exists().where(
            _Enrollment.student_id == Student.id, enrollment_scope(user, _Enrollment)
        )
    return Student.id.in_(own_student_ids(user))


def visible_student(db: Session, user: User, student_id: int) -> Student:
    student = db.scalar(select(Student).where(Student.id == student_id, student_scope(user)))
    if not student:
        # The same answer whether it is missing or off limits, so ids cannot be probed.
        raise not_found("Student")
    return student


def require_section(db: Session, user: User, year_id: int, section_id: int, subject_id=None):
    """Admins, teachers assigned there and (without a subject) the class teacher."""
    if user.role == Role.ADMIN:
        return
    allowed = user.role == Role.TEACHER and db.scalar(
        select(
            or_(
                teaches(user, year_id, section_id, subject_id),
                leads_class(user, section_id) if subject_id is None else false(),
            )
        )
    )
    if not allowed:
        raise forbidden("You are not assigned to this class.")
