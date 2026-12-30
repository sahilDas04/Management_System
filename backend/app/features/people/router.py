import csv
import io
import re
from typing import Annotated, Literal

from fastapi import APIRouter, File, Query, UploadFile
from pydantic import ValidationError
from sqlalchemy import func, or_, select
from sqlalchemy.orm import selectinload

from ...core.clock import today
from ...core.db import DB
from ...core.errors import Problem, invalid, not_found
from ...core.queries import Page, contains, get_or_404
from ...shared.files import csv_response, read_limited, remove_file, send_file, store_photo
from ...shared.models import StoredFile
from ...shared.refs import student_ref
from ..academics.models import AcademicYear, Classroom, Enrollment, Section
from ..auth.deps import Admin, CurrentUser, Staff
from ..auth.models import Role, User
from ..auth.security import end_sessions, hash_password, temporary_password
from .access import visible_student
from .models import Student, Teacher
from .schemas import ActiveIn, AdminUserIn, ContactIn, StudentIn, TeacherIn
from .service import (
    IMPORT_COLUMNS,
    MAX_IMPORT_ROWS,
    account,
    apply_student,
    apply_teacher,
    parse_import_date,
    photo_owner,
    save_account,
    student_detail,
    student_query,
    student_row,
    teacher_row,
)

router = APIRouter(tags=["people"])
StatusFilter = Literal["", "active", "inactive"]


@router.get("/students")
def list_students(
    db: DB, user: Staff, page: Page,
    q: Annotated[str, Query(max_length=100)] = "", status: StatusFilter = "",
    year_id: int | None = None, classroom_id: int | None = None, section_id: int | None = None,
    sort: str = "name",
):  # fmt: skip
    query = student_query(user, q, status, year_id, classroom_id, section_id, sort)
    return page.run(db, query, student_row)


@router.get("/students/export")
def export_students(
    db: DB, user: Staff,
    q: Annotated[str, Query(max_length=100)] = "", status: StatusFilter = "",
    year_id: int | None = None, classroom_id: int | None = None, section_id: int | None = None,
):  # fmt: skip
    students = db.scalars(student_query(user, q, status, year_id, classroom_id, section_id, "name"))

    def rows():
        for s in students:
            for e in s.enrollments or [None]:
                yield [
                    s.admission_number, s.user.first_name, s.user.last_name, s.user.email,
                    s.user.phone, s.date_of_birth, s.guardian_name, s.guardian_phone,
                    s.admission_date, e.year.name if e else "",
                    e.section.classroom.name if e else "", e.section.name if e else "",
                    e.roll_number if e else "", "Active" if s.user.is_active else "Inactive",
                ]  # fmt: skip

    header = [
        "Admission number", "First name", "Last name", "Email", "Phone", "Date of birth",
        "Guardian name", "Guardian phone", "Admission date", "Academic year", "Class",
        "Section", "Roll number", "Status",
    ]  # fmt: skip
    return csv_response("students.csv", header, rows())


@router.post("/students", status_code=201)
def create_student(body: StudentIn, db: DB, admin: Admin):
    user, generated = save_account(db, body, Role.STUDENT, password=body.password)
    student = Student(user=user)
    apply_student(student, body)
    db.add(student)
    db.commit()
    db.refresh(student)
    return student_detail(student, admin) | {"temporary_password": generated}


@router.get("/students/import/template")
def import_template(_: Admin):
    return csv_response("student-import.csv", IMPORT_COLUMNS, [])


@router.post("/students/import")
def import_students(db: DB, _: Admin, file: Annotated[UploadFile, File()], dry_run: bool = True):
    """Check a CSV and, when dry_run is false and every row is valid, create everyone in it."""
    try:
        text = read_limited(file, 1024 * 1024, "file").decode("utf-8-sig")
        reader = csv.DictReader(io.StringIO(text), strict=True)
        header = [(h or "").strip().lower().replace(" ", "_") for h in reader.fieldnames or []]
        reader.fieldnames = header
        raw = [row for row in reader if any(v for v in row.values() if isinstance(v, str))]
    except (UnicodeDecodeError, csv.Error) as error:
        raise invalid(file="This is not a readable CSV file. Save it as CSV UTF-8.") from error
    missing = {"admission_number", "first_name"} - set(header)
    if missing:
        raise invalid(file=f"Missing columns: {', '.join(sorted(missing))}.")
    if not raw:
        raise invalid(file="The file has no student rows.")
    if len(raw) > MAX_IMPORT_ROWS:
        raise invalid(file=f"Import at most {MAX_IMPORT_ROWS} students at a time.")

    year = db.scalar(select(AcademicYear).where(AcademicYear.is_current))
    sections = {(s.classroom.name.lower(), s.name.lower()): s for s in db.scalars(select(Section))}
    usernames = {u.lower() for u in db.scalars(select(User.username))}
    admissions = {a.lower() for a in db.scalars(select(Student.admission_number))}
    rolls = (
        set(
            db.execute(
                select(Enrollment.section_id, Enrollment.roll_number).where(
                    Enrollment.year_id == year.id
                )
            )
            .tuples()
            .all()
        )
        if year
        else set()
    )

    problems, ready = [], []
    for line, row in enumerate(raw, start=2):
        cell = {k: (row.get(k) or "").strip() for k in IMPORT_COLUMNS}
        errors = []
        username = re.sub(r"[^\w@.+-]", "-", cell["admission_number"].lower())
        try:
            body = StudentIn(
                username=username,
                admission_date=parse_import_date(cell["admission_date"]) or today(),
                date_of_birth=parse_import_date(cell["date_of_birth"]),
                **{
                    k: cell[k]
                    for k in ("admission_number", "first_name", "last_name", "email", "phone",
                              "address", "guardian_name", "guardian_phone")
                },
            )  # fmt: skip
        except ValidationError as error:
            errors += [
                f"{e['loc'][0] if e['loc'] else 'row'}: {e['msg'].removeprefix('Value error, ')}"
                for e in error.errors()
            ]
        except ValueError as error:
            errors.append(str(error))
        if username in usernames or cell["admission_number"].lower() in admissions:
            errors.append("This admission number is already in use.")
        usernames.add(username)
        admissions.add(cell["admission_number"].lower())

        place = None
        if cell["class"] or cell["section"] or cell["roll_number"]:
            section = sections.get((cell["class"].lower(), cell["section"].lower()))
            if not year:
                errors.append("Set a current academic year before enrolling students.")
            elif not section:
                errors.append(f"No class '{cell['class']}' with section '{cell['section']}'.")
            elif not cell["roll_number"].isascii() or not re.fullmatch(
                r"[1-9]\d{0,4}", cell["roll_number"]
            ):
                errors.append("Roll number must be a whole number.")
            else:
                place = (section.id, int(cell["roll_number"]))
                if place in rolls:
                    errors.append(f"Roll number {place[1]} is taken in {section.label}.")
                rolls.add(place)
        if errors:
            problems.append({"line": line, "name": cell["first_name"], "errors": errors})
        else:
            ready.append((body, place))

    created = []
    if not dry_run and not problems:
        for body, place in ready:
            password = temporary_password()
            user = User(
                username=body.username, first_name=body.first_name, last_name=body.last_name,
                email=body.email, phone=body.phone, role=Role.STUDENT,
                password_hash=hash_password(password), must_change_password=True,
            )  # fmt: skip
            student = Student(user=user)
            apply_student(student, body)
            if place:
                student.enrollments.append(
                    Enrollment(year_id=year.id, section_id=place[0], roll_number=place[1])
                )
            db.add(student)
            created.append(
                {
                    "name": user.full_name,
                    "username": user.username,
                    "temporary_password": password,
                }
            )
        db.commit()
    return {"rows": len(raw), "valid": len(ready), "problems": problems, "created": created}


@router.get("/students/{student_id}")
def get_student(student_id: int, db: DB, user: CurrentUser):
    return student_detail(visible_student(db, user, student_id), user)


@router.put("/students/{student_id}")
def update_student(student_id: int, body: StudentIn, db: DB, admin: Admin):
    student = get_or_404(db, Student, student_id)
    save_account(db, body, Role.STUDENT, student.user, body.password)
    apply_student(student, body)
    db.commit()
    return student_detail(student, admin)


@router.put("/me/contact", status_code=204)
def update_own_contact(body: ContactIn, db: DB, user: CurrentUser):
    user.email, user.phone = body.email, body.phone
    if user.student:
        user.student.address = body.address
        user.student.date_of_birth = body.date_of_birth
        user.student.guardian_name = body.guardian_name
        user.student.guardian_phone = body.guardian_phone
    elif user.teacher:
        user.teacher.address = body.address
    db.commit()


@router.get("/me/contact")
def get_own_contact(user: CurrentUser):
    s = user.student
    return {
        "email": user.email,
        "phone": user.phone,
        "address": (s or user.teacher).address if (s or user.teacher) else "",
        "date_of_birth": s.date_of_birth if s else None,
        "guardian_name": s.guardian_name if s else "",
        "guardian_phone": s.guardian_phone if s else "",
    }


Kind = Literal["students", "teachers"]


@router.get("/photos/{kind}/{owner_id}")
def get_photo(kind: Kind, owner_id: int, db: DB, user: CurrentUser):
    owner = photo_owner(db, user, kind, owner_id, write=False)
    stored = db.get(StoredFile, owner.photo_id) if owner.photo_id else None
    if not stored:
        raise not_found("Photo")
    return send_file(stored, inline=True)


@router.put("/photos/{kind}/{owner_id}", status_code=204)
def set_photo(
    kind: Kind, owner_id: int, db: DB, user: CurrentUser, photo: Annotated[UploadFile, File()]
):
    owner = photo_owner(db, user, kind, owner_id, write=True)
    old = owner.photo_id
    owner.photo_id = store_photo(db, photo).id
    db.flush()
    remove_file(db, old)
    db.commit()


@router.delete("/photos/{kind}/{owner_id}", status_code=204)
def delete_photo(kind: Kind, owner_id: int, db: DB, user: CurrentUser):
    owner = photo_owner(db, user, kind, owner_id, write=True)
    old, owner.photo_id = owner.photo_id, None
    db.flush()
    remove_file(db, old)
    db.commit()


# ---------------------------------------------------------------- parents


@router.post("/students/{student_id}/parents", status_code=201)
def add_parent(student_id: int, body: AdminUserIn, db: DB, _: Admin):
    """Create a parent account, or link an existing one with the same username."""
    student = get_or_404(db, Student, student_id)
    parent = db.scalar(select(User).where(func.lower(User.username) == body.username.lower()))
    generated = None
    if parent and parent.role != Role.PARENT:
        raise invalid(username="That username belongs to someone who is not a parent.")
    if not parent:
        parent, generated = save_account(db, body, Role.PARENT)
    if parent not in student.parents:
        student.parents.append(parent)
    db.commit()
    return account(parent) | {"temporary_password": generated}


@router.delete("/students/{student_id}/parents/{user_id}", status_code=204)
def unlink_parent(student_id: int, user_id: int, db: DB, _: Admin):
    student = get_or_404(db, Student, student_id)
    parent = next((p for p in student.parents if p.id == user_id), None)
    if not parent:
        raise not_found("Parent")
    student.parents.remove(parent)
    db.commit()


@router.get("/teachers")
def list_teachers(
    db: DB, _: Admin, page: Page,
    q: Annotated[str, Query(max_length=100)] = "", status: StatusFilter = "", sort: str = "name",
):  # fmt: skip
    query = select(Teacher).join(Teacher.user).options(selectinload(Teacher.assignments))
    if q := q.strip():
        full_name = func.concat(User.first_name, " ", User.last_name)
        query = query.where(
            or_(
                *(
                    contains(c, q)
                    for c in (full_name, User.username, User.email, Teacher.employee_id,
                              Teacher.qualification)
                )
            )
        )  # fmt: skip
    if status:
        query = query.where(User.is_active == (status == "active"))
    column = Teacher.employee_id if sort.lstrip("-") == "employee" else User.first_name
    order = column.desc() if sort.startswith("-") else column
    return page.run(db, query.order_by(order, Teacher.id), teacher_row)


@router.post("/teachers", status_code=201)
def create_teacher(body: TeacherIn, db: DB, _: Admin):
    user, generated = save_account(db, body, Role.TEACHER, password=body.password)
    teacher = Teacher(user=user)
    apply_teacher(teacher, body)
    db.add(teacher)
    db.commit()
    db.refresh(teacher)
    return teacher_row(teacher) | {"temporary_password": generated}


@router.get("/teachers/{teacher_id}")
def get_teacher(teacher_id: int, db: DB, user: CurrentUser):
    teacher = db.get(Teacher, teacher_id)
    if not teacher or (user.role != Role.ADMIN and teacher.user_id != user.id):
        raise not_found("Teacher")
    homerooms = db.scalars(select(Classroom.name).where(Classroom.class_teacher_id == teacher_id))
    return teacher_row(teacher) | {"class_teacher_of": list(homerooms)}


@router.put("/teachers/{teacher_id}")
def update_teacher(teacher_id: int, body: TeacherIn, db: DB, _: Admin):
    teacher = get_or_404(db, Teacher, teacher_id)
    save_account(db, body, Role.TEACHER, teacher.user, body.password)
    apply_teacher(teacher, body)
    db.commit()
    return teacher_row(teacher)


# ---------------------------------------------------------------- accounts


@router.get("/users")
def list_users(
    db: DB, _: Admin, page: Page,
    q: Annotated[str, Query(max_length=100)] = "", role: Role | None = None,
):  # fmt: skip
    query = select(User).options(selectinload(User.children))
    if q := q.strip():
        full_name = func.concat(User.first_name, " ", User.last_name)
        query = query.where(or_(*(contains(c, q) for c in (full_name, User.username, User.email))))
    if role:
        query = query.where(User.role == role)
    return page.run(
        db,
        query.order_by(User.first_name, User.last_name, User.id),
        lambda u: account(u) | {"children": [student_ref(s) for s in u.children]},
    )


@router.post("/users", status_code=201)
def create_admin(body: AdminUserIn, db: DB, _: Admin):
    user, generated = save_account(db, body, Role.ADMIN)
    db.commit()
    return account(user) | {"temporary_password": generated}


@router.put("/users/{user_id}/active")
def set_active(user_id: int, body: ActiveIn, db: DB, admin: Admin):
    user = get_or_404(db, User, user_id)
    if user.id == admin.id:
        raise Problem("You cannot deactivate your own account.")
    user.is_active = body.is_active
    if not body.is_active:
        end_sessions(db, user.id)
    db.commit()
    return account(user)


@router.post("/users/{user_id}/reset-password")
def admin_reset_password(user_id: int, db: DB, admin: Admin):
    user = get_or_404(db, User, user_id)
    if user.id == admin.id:
        raise Problem("Change your own password from your account page.")
    password = temporary_password()
    user.password_hash = hash_password(password)
    user.must_change_password = True
    end_sessions(db, user.id)
    db.commit()
    return {"username": user.username, "temporary_password": password}
