"""Login accounts, students and teachers."""

from datetime import date, datetime

from sqlalchemy import Select, func, or_, select
from sqlalchemy.orm import Session, selectinload

from ...core.errors import forbidden, invalid, not_found
from ...core.queries import contains, get_or_404
from ...shared.refs import enrollment_ref, section_ref, student_ref
from ..academics.models import Enrollment, Section
from ..auth.models import Role, User
from ..auth.security import end_sessions, hash_password, password_problem, temporary_password
from .access import enrollment_scope, student_scope, visible_student
from .models import Student, Teacher
from .schemas import AdminUserIn, StudentIn, TeacherIn


def account(user: User) -> dict:
    return {
        "id": user.id,
        "username": user.username,
        "first_name": user.first_name,
        "last_name": user.last_name,
        "name": user.full_name,
        "email": user.email,
        "phone": user.phone,
        "role": user.role,
        "is_active": user.is_active,
        "last_login": user.last_login,
    }


def save_account(
    db: Session, body: AdminUserIn, role: Role, user: User | None = None, password: str = ""
) -> tuple[User, str | None]:
    """Create or update a login. Returns the account and a generated password, if any."""
    clash = select(User.id).where(func.lower(User.username) == body.username.lower())
    if user:
        clash = clash.where(User.id != user.id)
    if db.scalar(clash):
        raise invalid(username="This username is already in use.")

    creating = user is None
    if creating:
        user = User(role=role)
    user.username, user.first_name, user.last_name = body.username, body.first_name, body.last_name
    user.email, user.phone = body.email, body.phone

    generated = None
    if creating and not password:
        password = generated = temporary_password()
    if password:
        if not generated and (problem := password_problem(password, user)):
            raise invalid(password=problem)
        user.password_hash = hash_password(password)
        # Someone else chose this password, so its owner replaces it at first sign-in.
        user.must_change_password = True
        if not creating:
            end_sessions(db, user.id)
    if creating:
        db.add(user)
        db.flush()
    return user, generated


def student_row(student: Student) -> dict:
    current = student.current_enrollment
    return student_ref(student) | {
        "is_active": student.user.is_active,
        "guardian_name": student.guardian_name,
        "guardian_phone": student.guardian_phone,
        "enrollment": enrollment_ref(current) if current else None,
    }


def student_query(
    user: User, q: str, status: str, year_id: int | None, classroom_id: int | None,
    section_id: int | None, sort: str,
) -> Select:  # fmt: skip
    query = (
        select(Student)
        .join(Student.user)
        .where(student_scope(user))
        .options(selectinload(Student.enrollments))
    )
    if q := q.strip():
        full_name = func.concat(User.first_name, " ", User.last_name)
        query = query.where(
            or_(
                contains(full_name, q),
                contains(User.username, q),
                contains(User.email, q),
                contains(Student.admission_number, q),
            )
        )
    if status:
        query = query.where(User.is_active == (status == "active"))
    if year_id or classroom_id or section_id:
        match = select(Enrollment.student_id).join(Section, Section.id == Enrollment.section_id)
        if year_id:
            match = match.where(Enrollment.year_id == year_id)
        if classroom_id:
            match = match.where(Section.classroom_id == classroom_id)
        if section_id:
            match = match.where(Enrollment.section_id == section_id)
        query = query.where(Student.id.in_(match.where(enrollment_scope(user))))
    columns = {
        "name": (User.first_name, User.last_name),
        "admission": (Student.admission_number,),
        "created": (Student.created_at,),
    }
    chosen = columns.get(sort.lstrip("-"), columns["name"])
    if sort.startswith("-"):
        chosen = tuple(c.desc() for c in chosen)
    return query.order_by(*chosen, Student.id)


def student_detail(student: Student, user: User) -> dict:
    data = student_row(student) | {
        "account": account(student.user),
        "date_of_birth": student.date_of_birth,
        "address": student.address,
        "admission_date": student.admission_date,
        "enrollments": [
            enrollment_ref(e)
            for e in sorted(student.enrollments, key=lambda e: e.year.start_date, reverse=True)
        ],
        "parents": [],
    }
    if user.role == Role.ADMIN:
        data["parents"] = [account(p) for p in student.parents]
    return data


def apply_student(student: Student, body: StudentIn) -> None:
    for field in (
        "admission_number", "admission_date", "date_of_birth", "address", "guardian_name",
        "guardian_phone",
    ):  # fmt: skip
        setattr(student, field, getattr(body, field))


IMPORT_COLUMNS = [
    "admission_number", "first_name", "last_name", "email", "phone", "date_of_birth",
    "admission_date", "address", "guardian_name", "guardian_phone", "class", "section",
    "roll_number",
]  # fmt: skip
MAX_IMPORT_ROWS = 300


def parse_import_date(value: str) -> date | None:
    if not value:
        return None
    for pattern in ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y"):
        try:
            return datetime.strptime(value, pattern).date()
        except ValueError:
            continue
    raise ValueError(f"'{value}' is not a date. Use YYYY-MM-DD.")


def photo_owner(db, user: User, kind: str, owner_id: int, write: bool) -> Student | Teacher:
    if kind == "students":
        owner = visible_student(db, user, owner_id)
    else:
        owner = get_or_404(db, Teacher, owner_id)
        if user.role != Role.ADMIN and owner.user_id != user.id:
            raise not_found("Teacher")
    if write and user.role != Role.ADMIN and owner.user_id != user.id:
        raise forbidden()
    return owner


def teacher_row(teacher: Teacher) -> dict:
    return {
        "id": teacher.id,
        "name": teacher.user.full_name,
        "employee_id": teacher.employee_id,
        "qualification": teacher.qualification,
        "joining_date": teacher.joining_date,
        "address": teacher.address,
        "can_publish_notices": teacher.user.can_publish_notices,
        "is_active": teacher.user.is_active,
        "has_photo": teacher.photo_id is not None,
        "account": account(teacher.user),
        "assignments": [
            {
                "id": a.id,
                "subject": a.subject.name,
                "section": section_ref(a.section),
                "year": a.year.name,
                "is_current": a.year.is_current,
            }
            for a in teacher.assignments
        ],
    }


def apply_teacher(teacher: Teacher, body: TeacherIn) -> None:
    for field in ("employee_id", "joining_date", "qualification", "address"):
        setattr(teacher, field, getattr(body, field))
    teacher.user.can_publish_notices = body.can_publish_notices
