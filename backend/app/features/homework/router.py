from typing import Annotated, Literal

from fastapi import APIRouter, File, Form, UploadFile
from sqlalchemy import func, or_, select, true
from sqlalchemy.orm import selectinload

from ...core.clock import now, today
from ...core.db import DB
from ...core.errors import Problem, forbidden, invalid, not_found
from ...core.queries import Page, get_or_404
from ...shared.files import remove_file, send_file, store_document
from ...shared.models import StoredFile
from ...shared.refs import student_ref
from ..academics.models import Enrollment
from ..auth.deps import CurrentUser, Staff
from ..auth.models import Role, User
from ..people.access import enrollment_scope, require_section, teaches, visible_student
from ..people.models import Student
from .models import Homework, HomeworkSubmission
from .schemas import HomeworkIn, ReviewIn
from .service import homework_row, own_homework, staff_homework, submission_row

router = APIRouter(tags=["homework"])


@router.get("/homework")
def list_homework(
    db: DB, user: Staff, page: Page, section_id: int | None = None,
    when: Literal["", "open", "past"] = "",
):  # fmt: skip
    query = staff_homework(user)
    if section_id:
        query = query.where(Homework.section_id == section_id)
    if when == "open":
        query = query.where(Homework.due_date >= today())
    elif when == "past":
        query = query.where(Homework.due_date < today())
    result = page.run(
        db, query.order_by(Homework.due_date.desc(), Homework.id.desc()), homework_row
    )
    counts = {
        row.homework_id: row
        for row in db.execute(
            select(
                HomeworkSubmission.homework_id,
                func.count().label("submitted"),
                func.count(HomeworkSubmission.reviewed_at).label("reviewed"),
            )
            .where(HomeworkSubmission.homework_id.in_([h["id"] for h in result["items"]]))
            .group_by(HomeworkSubmission.homework_id)
        )
    }
    for item in result["items"]:
        row = counts.get(item["id"])
        item["submitted"] = row.submitted if row else 0
        item["to_review"] = row.submitted - row.reviewed if row else 0
    return result


@router.post("/homework", status_code=201)
def create_homework(body: HomeworkIn, db: DB, user: Staff):
    require_section(db, user, body.year_id, body.section_id, body.subject_id)
    homework = Homework(**body.model_dump(), created_by_id=user.id)
    db.add(homework)
    db.commit()
    return homework_row(homework)


@router.get("/homework/{homework_id}")
def get_homework(homework_id: int, db: DB, user: Staff):
    homework = own_homework(db, user, homework_id)
    submissions = {
        s.enrollment_id: s
        for s in db.scalars(
            select(HomeworkSubmission)
            .where(HomeworkSubmission.homework_id == homework_id)
            .options(selectinload(HomeworkSubmission.file))
        )
    }
    enrollments = db.scalars(
        select(Enrollment)
        .join(Enrollment.student)
        .join(Student.user)
        .where(
            Enrollment.year_id == homework.year_id, Enrollment.section_id == homework.section_id,
            or_(User.is_active, Enrollment.id.in_(submissions)),
        )
        .options(selectinload(Enrollment.student))
        .order_by(Enrollment.roll_number)
    )  # fmt: skip
    return homework_row(homework) | {
        "students": [
            {
                "student": student_ref(e.student),
                "roll_number": e.roll_number,
                "submission": submission_row(submissions.get(e.id), homework),
            }
            for e in enrollments
        ]
    }


@router.put("/homework/{homework_id}")
def update_homework(homework_id: int, body: HomeworkIn, db: DB, user: Staff):
    homework = own_homework(db, user, homework_id)
    keys = ("year_id", "section_id", "subject_id")
    if any(getattr(body, k) != getattr(homework, k) for k in keys):
        raise Problem("Homework cannot be moved to another class or subject.", 422)
    homework.title, homework.instructions = body.title, body.instructions
    homework.due_date, homework.max_marks = body.due_date, body.max_marks
    db.commit()
    return homework_row(homework)


@router.delete("/homework/{homework_id}", status_code=204)
def delete_homework(homework_id: int, db: DB, user: Staff):
    db.delete(own_homework(db, user, homework_id))
    db.commit()


@router.put("/homework/submissions/{submission_id}/review")
def review(submission_id: int, body: ReviewIn, db: DB, user: Staff):
    submission = get_or_404(db, HomeworkSubmission, submission_id, "Submission")
    homework = own_homework(db, user, submission.homework_id)
    if body.marks is not None and homework.max_marks is None:
        raise invalid(marks="This homework is not marked out of anything. Leave feedback instead.")
    if body.marks is not None and body.marks > homework.max_marks:
        raise invalid(marks=f"The maximum is {homework.max_marks}.")
    submission.marks, submission.feedback = body.marks, body.feedback
    submission.reviewed_at = now()
    db.commit()
    return submission_row(submission, homework)


@router.get("/homework/submissions/{submission_id}/file")
def submission_file(submission_id: int, db: DB, user: CurrentUser):
    submission = get_or_404(db, HomeworkSubmission, submission_id, "File")
    if user.role in (Role.ADMIN, Role.TEACHER):
        own_homework(db, user, submission.homework_id)
    else:
        visible_student(db, user, submission.enrollment.student_id)
    stored = db.get(StoredFile, submission.file_id) if submission.file_id else None
    if not stored:
        raise not_found("File")
    return send_file(stored)


@router.get("/students/{student_id}/homework")
def student_homework(student_id: int, db: DB, user: CurrentUser):
    enrollment = visible_student(db, user, student_id).current_enrollment
    if not enrollment:
        return []
    query = (
        select(Homework, HomeworkSubmission)
        .outerjoin(
            HomeworkSubmission,
            (HomeworkSubmission.homework_id == Homework.id)
            & (HomeworkSubmission.enrollment_id == enrollment.id),
        )
        .where(Homework.year_id == enrollment.year_id, Homework.section_id == enrollment.section_id)
        .where(
            teaches(user, Homework.year_id, Homework.section_id, Homework.subject_id)
            if user.role == Role.TEACHER
            else true()
        )
        .order_by(Homework.due_date.desc(), Homework.id.desc())
        .limit(200)
    )
    return [homework_row(h) | {"submission": submission_row(s, h)} for h, s in db.execute(query)]


@router.put("/homework/{homework_id}/submission")
def submit(
    homework_id: int, db: DB, user: CurrentUser,
    answer: Annotated[str, Form(max_length=20_000)] = "",
    file: Annotated[UploadFile | None, File()] = None,
    keep_file: Annotated[bool, Form()] = False,
):  # fmt: skip
    if user.role != Role.STUDENT:
        raise forbidden("Only the student can hand in homework.")
    homework = get_or_404(db, Homework, homework_id)
    enrollment = db.scalar(
        select(Enrollment)
        .where(
            Enrollment.year_id == homework.year_id,
            Enrollment.section_id == homework.section_id,
            enrollment_scope(user),
        )
        .with_for_update(of=Enrollment)
    )
    if not enrollment:
        raise not_found("Homework")
    submission = db.scalar(
        select(HomeworkSubmission).where(
            HomeworkSubmission.homework_id == homework_id,
            HomeworkSubmission.enrollment_id == enrollment.id,
        )
    )
    if submission and submission.reviewed_at:
        raise Problem("Your teacher has already reviewed this, so it cannot be changed.", 409)
    answer = answer.strip()
    if not submission:
        submission = HomeworkSubmission(homework_id=homework_id, enrollment_id=enrollment.id)
    old_file = submission.file_id
    if file:
        submission.file_id = store_document(db, file).id
    elif not keep_file:
        submission.file_id = None
    if not answer and not submission.file_id:
        raise invalid(answer="Write an answer or attach a file.")
    submission.answer, submission.submitted_at = answer, now()
    db.add(submission)
    db.flush()
    if old_file and old_file != submission.file_id:
        remove_file(db, old_file)
    db.commit()
    db.refresh(submission)
    return submission_row(submission, homework)
