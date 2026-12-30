from sqlalchemy import or_, select

from ...core.clock import today
from ...core.errors import forbidden, not_found
from ...shared.crud import plain
from ..academics.models import Classroom, Enrollment, Section, TeachingAssignment
from ..auth.models import Role, User
from ..people.access import enrollment_scope
from ..people.models import Teacher
from .models import Audience, Notice


def can_publish(user: User) -> bool:
    return user.role == Role.ADMIN or (user.role == Role.TEACHER and user.can_publish_notices)


def live_notices(user: User):
    """What this person should be reading today."""
    query = select(Notice).where(
        Notice.is_published,
        Notice.publish_date <= today(),
        or_(Notice.expiry_date.is_(None), Notice.expiry_date >= today()),
    )
    if user.role == Role.ADMIN:
        return query
    if user.role == Role.TEACHER:
        groups = [Audience.ALL, Audience.TEACHERS]
        own = Teacher.user_id == user.id
        classrooms = (
            select(Section.classroom_id)
            .join(TeachingAssignment, TeachingAssignment.section_id == Section.id)
            .join(Teacher, Teacher.id == TeachingAssignment.teacher_id)
            .where(own)
            .union(
                select(Classroom.id)
                .join(Teacher, Teacher.id == Classroom.class_teacher_id)
                .where(own)
            )
        )
    else:
        groups = [Audience.ALL, Audience.STUDENTS]
        classrooms = (
            select(Section.classroom_id)
            .join(Enrollment, Enrollment.section_id == Section.id)
            .where(enrollment_scope(user))
        )
    return query.where(
        or_(
            Notice.audience.in_(groups),
            (Notice.audience == Audience.CLASS) & Notice.classroom_id.in_(classrooms),
        )
    )


def notice_row(notice: Notice, user: User) -> dict:
    return plain(notice) | {
        "classroom": notice.classroom.name if notice.classroom else None,
        "author": notice.author.full_name if notice.author else None,
        "can_edit": can_publish(user) and (user.role == Role.ADMIN or notice.author_id == user.id),
    }


def readable(user: User):
    if user.role == Role.ADMIN:
        return select(Notice)
    ids = live_notices(user).with_only_columns(Notice.id)
    if can_publish(user):
        return select(Notice).where(or_(Notice.id.in_(ids), Notice.author_id == user.id))
    return select(Notice).where(Notice.id.in_(ids))


def editable_notice(db, user: User, notice_id: int) -> Notice:
    notice = db.scalar(readable(user).where(Notice.id == notice_id))
    if not notice:
        raise not_found("Notice")
    if not can_publish(user) or (user.role != Role.ADMIN and notice.author_id != user.id):
        raise forbidden("You can only change notices you wrote.")
    return notice
