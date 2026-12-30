from fastapi import APIRouter
from sqlalchemy import exists, func, or_, select
from sqlalchemy.orm import selectinload

from ...core.db import DB
from ...core.errors import Problem, invalid
from ...core.queries import Page, get_or_404
from ...shared.crud import add_crud, plain
from ...shared.refs import section_ref
from ..auth.deps import Admin, Staff
from ..auth.models import Role, User
from ..people.access import leads_class, teaches
from ..people.models import Student, Teacher
from .models import AcademicYear, Classroom, Enrollment, Section, Subject, TeachingAssignment
from .schemas import (
    AssignmentIn,
    ClassroomIn,
    EnrollmentIn,
    PromoteIn,
    SectionIn,
    SubjectIn,
    YearIn,
)
from .service import (
    apply_classroom,
    assignment_row,
    check_enrollment,
    classroom_row,
    enrollment_row,
    one_current_year,
    section_counts,
)

router = APIRouter(tags=["academics"])


@router.get("/options")
def options(db: DB, user: Staff):
    """Everything the filter and form menus need, limited to what this person works with."""
    sections = select(Section).join(Section.classroom).order_by(Classroom.name, Section.name)
    admin = user.role == Role.ADMIN
    assignments = select(TeachingAssignment).order_by(TeachingAssignment.id)
    if not admin:
        sections = sections.where(
            or_(
                exists().where(AcademicYear.id > 0, teaches(user, AcademicYear.id, Section.id)),
                leads_class(user, Section.id),
            )
        )
        assignments = assignments.join(TeachingAssignment.teacher).where(Teacher.user_id == user.id)
    own = list(db.scalars(assignments).unique()) if not admin else []
    teachers = (
        db.scalars(
            select(Teacher).join(Teacher.user).where(User.is_active).order_by(User.first_name)
        )
        if admin
        else []
    )
    return {
        "years": [
            plain(y)
            for y in db.scalars(select(AcademicYear).order_by(AcademicYear.start_date.desc()))
        ],
        "classrooms": [
            {
                "id": c.id,
                "name": c.name,
                "class_teacher_id": c.class_teacher_id,
                "subject_ids": [s.id for s in c.subjects],
            }
            for c in db.scalars(
                select(Classroom).options(selectinload(Classroom.subjects)).order_by(Classroom.name)
            )
        ],
        "sections": [section_ref(s) | {"name": s.name} for s in db.scalars(sections).unique()],
        "subjects": [plain(s) for s in db.scalars(select(Subject).order_by(Subject.name))],
        "teachers": [{"id": t.id, "name": t.user.full_name} for t in teachers],
        # What a teacher teaches: limits the homework and marks forms.
        "teaching": [
            {"year_id": a.year_id, "section_id": a.section_id, "subject_id": a.subject_id}
            for a in own
        ],
    }


add_crud(
    router, "/years", AcademicYear, YearIn,
    lambda: select(AcademicYear).order_by(AcademicYear.start_date.desc()),
    before_save=one_current_year,
)  # fmt: skip
add_crud(router, "/subjects", Subject, SubjectIn, lambda: select(Subject).order_by(Subject.name))


@router.get("/classrooms")
def list_classrooms(db: DB, _: Admin):
    counts = section_counts(db)
    rows = db.scalars(
        select(Classroom)
        .options(
            selectinload(Classroom.subjects),
            selectinload(Classroom.sections),
            selectinload(Classroom.class_teacher),
        )
        .order_by(Classroom.name)
    )
    return [classroom_row(c, counts) for c in rows]


@router.post("/classrooms", status_code=201)
def create_classroom(body: ClassroomIn, db: DB, _: Admin):
    classroom = Classroom()
    apply_classroom(db, classroom, body)
    db.add(classroom)
    db.commit()
    return classroom_row(classroom, {})


@router.put("/classrooms/{classroom_id}")
def update_classroom(classroom_id: int, body: ClassroomIn, db: DB, _: Admin):
    classroom = get_or_404(db, Classroom, classroom_id, "Class")
    apply_classroom(db, classroom, body)
    db.commit()
    db.expire(classroom)
    return classroom_row(classroom, section_counts(db))


@router.delete("/classrooms/{classroom_id}", status_code=204)
def delete_classroom(classroom_id: int, db: DB, _: Admin):
    db.delete(get_or_404(db, Classroom, classroom_id, "Class"))
    db.commit()


add_crud(
    router, "/sections", Section, SectionIn,
    lambda: select(Section).join(Section.classroom).order_by(Classroom.name, Section.name),
    lambda s: section_ref(s) | {"name": s.name},
)  # fmt: skip


# ---------------------------------------------------------------- enrolments


@router.get("/enrollments")
def list_enrollments(
    db: DB, _: Admin, page: Page, year_id: int | None = None, section_id: int | None = None
):
    query = select(Enrollment).options(selectinload(Enrollment.student))
    if year_id:
        query = query.where(Enrollment.year_id == year_id)
    if section_id:
        query = query.where(Enrollment.section_id == section_id)
    query = query.order_by(Enrollment.year_id.desc(), Enrollment.section_id, Enrollment.roll_number)
    return page.run(db, query, enrollment_row)


@router.post("/enrollments", status_code=201)
def create_enrollment(body: EnrollmentIn, db: DB, _: Admin):
    check_enrollment(db, body, None)
    enrollment = Enrollment(**body.model_dump())
    db.add(enrollment)
    db.commit()
    return enrollment_row(enrollment)


@router.put("/enrollments/{enrollment_id}")
def update_enrollment(enrollment_id: int, body: EnrollmentIn, db: DB, _: Admin):
    enrollment = get_or_404(db, Enrollment, enrollment_id)
    if (body.student_id, body.year_id) != (enrollment.student_id, enrollment.year_id):
        raise Problem("Move a student by changing the section, not the student or year.", 422)
    enrollment.section_id, enrollment.roll_number = body.section_id, body.roll_number
    db.commit()
    db.expire(enrollment)
    return enrollment_row(enrollment)


@router.delete("/enrollments/{enrollment_id}", status_code=204)
def delete_enrollment(enrollment_id: int, db: DB, _: Admin):
    db.delete(get_or_404(db, Enrollment, enrollment_id))
    db.commit()


@router.post("/enrollments/promote")
def promote(body: PromoteIn, db: DB, _: Admin):
    """Enrol everyone active in one section into a section of another year."""
    if body.from_year_id == body.to_year_id:
        raise invalid(to_year_id="Choose a different year to move into.")
    get_or_404(db, AcademicYear, body.to_year_id, "Academic year")
    get_or_404(db, Section, body.to_section_id)
    already = select(Enrollment.student_id).where(Enrollment.year_id == body.to_year_id)
    source = db.scalars(
        select(Enrollment)
        .join(Enrollment.student)
        .join(Student.user)
        .where(
            Enrollment.year_id == body.from_year_id,
            Enrollment.section_id == body.from_section_id,
            User.is_active,
            Enrollment.student_id.not_in(already),
        )
        .order_by(Enrollment.roll_number)
    ).all()
    last = db.scalar(
        select(func.coalesce(func.max(Enrollment.roll_number), 0)).where(
            Enrollment.year_id == body.to_year_id, Enrollment.section_id == body.to_section_id
        )
    )
    db.add_all(
        Enrollment(
            student_id=e.student_id, year_id=body.to_year_id, section_id=body.to_section_id,
            roll_number=last + position,
        )
        for position, e in enumerate(source, start=1)
    )  # fmt: skip
    db.commit()
    return {"promoted": len(source)}


add_crud(
    router, "/assignments", TeachingAssignment, AssignmentIn,
    lambda: select(TeachingAssignment)
    .options(selectinload(TeachingAssignment.teacher))
    .order_by(TeachingAssignment.year_id.desc(), TeachingAssignment.section_id),
    assignment_row,
)  # fmt: skip
