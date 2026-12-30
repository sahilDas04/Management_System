from decimal import Decimal

from fastapi import APIRouter
from sqlalchemy import func, select, true

from ...core.db import DB
from ...core.errors import Problem, invalid, not_found
from ...core.queries import Page, get_or_404
from ...shared.crud import add_crud, plain
from ...shared.files import csv_response
from ...shared.refs import section_ref, student_ref
from ..academics.models import Enrollment
from ..auth.deps import Admin, CurrentUser, Staff
from ..auth.models import Role, User
from ..people.access import require_section, teaches, visible_student
from ..people.models import Student
from .models import Exam, ExamSubject, GradeScale, Mark
from .results import add_positions, exam_results
from .schemas import ExamIn, ExamSubjectIn, GradeScaleIn, MarksIn
from .service import (
    candidates,
    exam_row,
    paper_for_marking,
    paper_row,
    paper_scope,
    section_results,
    visible_exam,
    visible_exams,
)

router = APIRouter(tags=["exams"])


@router.get("/exams")
def list_exams(db: DB, user: CurrentUser, page: Page, year_id: int | None = None):
    query = visible_exams(user)
    if year_id:
        query = query.where(Exam.year_id == year_id)
    return page.run(db, query.order_by(Exam.start_date.desc(), Exam.id.desc()), exam_row)


@router.post("/exams", status_code=201)
def create_exam(body: ExamIn, db: DB, _: Admin):
    exam = Exam(**body.model_dump())
    db.add(exam)
    db.commit()
    return exam_row(exam)


@router.put("/exams/{exam_id}")
def update_exam(exam_id: int, body: ExamIn, db: DB, _: Admin):
    exam = get_or_404(db, Exam, exam_id)
    if body.year_id != exam.year_id and db.scalar(
        select(ExamSubject.id).where(ExamSubject.exam_id == exam_id).limit(1)
    ):
        raise invalid(year_id="Remove the exam's papers before moving it to another year.")
    for key, value in body.model_dump().items():
        setattr(exam, key, value)
    db.commit()
    db.expire(exam)
    return exam_row(exam)


@router.delete("/exams/{exam_id}", status_code=204)
def delete_exam(exam_id: int, db: DB, _: Admin):
    # The database refuses this while papers exist, so marks are never lost by accident.
    db.delete(get_or_404(db, Exam, exam_id))
    db.commit()


@router.get("/exams/{exam_id}")
def get_exam(exam_id: int, db: DB, user: CurrentUser):
    exam = visible_exam(db, user, exam_id)
    can_mark = true() if user.role == Role.ADMIN else teaches(
        user, Exam.year_id, ExamSubject.section_id, ExamSubject.subject_id
    )  # fmt: skip
    papers = db.execute(
        select(ExamSubject, can_mark)
        .join(Exam, Exam.id == ExamSubject.exam_id)
        .where(ExamSubject.exam_id == exam_id, paper_scope(user))
    ).all()
    entered = dict(
        db.execute(
            select(Mark.exam_subject_id, func.count())
            .where(Mark.exam_subject_id.in_([p.id for p, _ in papers]))
            .group_by(Mark.exam_subject_id)
        )
        .tuples()
        .all()
    )
    enrolled = dict(
        db.execute(
            select(Enrollment.section_id, func.count())
            .join(Enrollment.student)
            .join(Student.user)
            .where(Enrollment.year_id == exam.year_id, User.is_active)
            .group_by(Enrollment.section_id)
        )
        .tuples()
        .all()
    )
    papers.sort(key=lambda row: (row[0].section.label, row[0].subject.name))
    return exam_row(exam) | {
        "papers": [
            paper_row(p, entered.get(p.id, 0), enrolled.get(p.section_id, 0), bool(mark))
            for p, mark in papers
        ]
    }


@router.post("/exams/{exam_id}/papers", status_code=201)
def add_paper(exam_id: int, body: ExamSubjectIn, db: DB, _: Admin):
    get_or_404(db, Exam, exam_id)
    paper = ExamSubject(exam_id=exam_id, **body.model_dump())
    db.add(paper)
    db.commit()
    return plain(paper)


@router.put("/papers/{paper_id}")
def update_paper(paper_id: int, body: ExamSubjectIn, db: DB, _: Admin):
    paper = get_or_404(db, ExamSubject, paper_id, "Paper")
    highest, count = db.execute(
        select(func.max(Mark.marks_obtained), func.count()).where(Mark.exam_subject_id == paper_id)
    ).one()
    if count and (body.section_id, body.subject_id) != (paper.section_id, paper.subject_id):
        raise Problem("Marks are already entered, so the class and subject cannot change.", 409)
    if highest is not None and highest > body.max_marks:
        raise invalid(max_marks=f"A mark of {highest} is already entered.")
    for key, value in body.model_dump().items():
        setattr(paper, key, value)
    db.commit()
    return plain(paper)


@router.delete("/papers/{paper_id}", status_code=204)
def delete_paper(paper_id: int, db: DB, _: Admin):
    db.delete(get_or_404(db, ExamSubject, paper_id, "Paper"))
    db.commit()


@router.get("/papers/{paper_id}/marks")
def get_marks(paper_id: int, db: DB, user: Staff):
    paper = paper_for_marking(db, user, paper_id)
    marks = {
        m.enrollment_id: m for m in db.scalars(select(Mark).where(Mark.exam_subject_id == paper_id))
    }
    return {
        "exam": exam_row(paper.exam),
        "subject": paper.subject.name,
        "section": section_ref(paper.section),
        "max_marks": paper.max_marks,
        "pass_marks": paper.pass_marks,
        "rows": [
            {
                "enrollment_id": e.id,
                "roll_number": e.roll_number,
                "student": student_ref(e.student),
                "marks": marks[e.id].marks_obtained if e.id in marks else None,
                "is_absent": marks[e.id].is_absent if e.id in marks else False,
            }
            for e in candidates(db, paper)
        ],
    }


@router.put("/papers/{paper_id}/marks")
def save_marks(paper_id: int, body: MarksIn, db: DB, user: Staff):
    paper = paper_for_marking(db, user, paper_id)
    # Serialises saves for one paper.
    db.execute(select(ExamSubject.id).where(ExamSubject.id == paper_id).with_for_update())
    allowed = {e.id for e in candidates(db, paper)}
    existing = {
        m.enrollment_id: m for m in db.scalars(select(Mark).where(Mark.exam_subject_id == paper_id))
    }
    errors = {}
    for row in body.rows:
        if row.enrollment_id not in allowed:
            raise Problem("The class list has changed. Reload the page and try again.", 409)
        if not row.is_absent and row.marks is not None and row.marks > paper.max_marks:
            errors[str(row.enrollment_id)] = f"The maximum is {paper.max_marks}."
    if errors:
        raise invalid(**errors)
    for row in body.rows:
        mark = existing.get(row.enrollment_id)
        if not row.is_absent and row.marks is None:
            if mark:
                db.delete(mark)
            continue
        if not mark:
            mark = Mark(exam_subject_id=paper_id, enrollment_id=row.enrollment_id)
            db.add(mark)
            existing[row.enrollment_id] = mark
        mark.is_absent = row.is_absent
        mark.marks_obtained = None if row.is_absent else row.marks
    db.commit()
    return {"saved": len(body.rows)}


@router.get("/exams/{exam_id}/results")
def results(exam_id: int, section_id: int, db: DB, user: Staff):
    rows = section_results(db, user, exam_id, section_id)
    done = [r for r in rows if r["outcome"] != "Incomplete"]
    subjects: dict[str, list[Decimal]] = {}
    for row in rows:
        for s in row["subjects"]:
            marks = subjects.setdefault(s["subject"], [])
            if s["marks"] is not None:
                marks.append(s["marks"] * 100 / s["max_marks"])
    return {
        "rows": rows,
        "stats": {
            "complete": len(done),
            "passed": sum(r["outcome"] == "Pass" for r in done),
            "average": round(sum(r["percentage"] for r in done) / len(done), 1) if done else None,
            "subjects": [
                {"subject": name, "average": round(sum(m) / len(m), 1) if m else None}
                for name, m in subjects.items()
            ],
        },
    }


@router.get("/exams/{exam_id}/results/export")
def export_results(exam_id: int, section_id: int, db: DB, user: Staff):
    header = [
        "Position", "Admission number", "Student", "Class", "Roll", "Total", "Maximum",
        "Percentage", "Grade", "Outcome",
    ]  # fmt: skip
    rows = (
        [
            r["position"], r["student"]["admission_number"], r["student"]["name"],
            r["enrollment"]["section"]["label"], r["enrollment"]["roll_number"], r["total"],
            r["max_total"], r["percentage"], r["grade"], r["outcome"],
        ]
        for r in section_results(db, user, exam_id, section_id)
    )  # fmt: skip
    return csv_response("exam-results.csv", header, rows)


@router.get("/exams/{exam_id}/report-card/{student_id}")
def report_card(exam_id: int, student_id: int, db: DB, user: CurrentUser):
    student = visible_student(db, user, student_id)
    exam = visible_exam(db, user, exam_id)
    enrollment = next((e for e in student.enrollments if e.year_id == exam.year_id), None)
    if not enrollment:
        raise not_found("Report card")
    if user.role == Role.TEACHER:
        require_section(db, user, exam.year_id, enrollment.section_id)
    rows = exam_results(db, exam, section_id=enrollment.section_id)
    add_positions(rows)
    row = next((r for r in rows if r["student"]["id"] == student_id), None)
    if not row:
        raise not_found("Report card")
    return {
        "exam": exam_row(exam),
        "guardian_name": student.guardian_name,
        "date_of_birth": student.date_of_birth,
        "class_size": len(rows),
        "result": row,
    }


@router.get("/students/{student_id}/results")
def student_results(student_id: int, db: DB, user: CurrentUser):
    student = visible_student(db, user, student_id)
    years = {e.year_id for e in student.enrollments}
    exams = db.scalars(
        visible_exams(user).where(Exam.year_id.in_(years)).order_by(Exam.start_date.desc())
    ).all()
    result = []
    for exam in exams:
        for row in exam_results(db, exam, student_id=student.id):
            result.append({"exam": exam_row(exam), **row})
    return result


add_crud(
    router, "/grade-scales", GradeScale, GradeScaleIn,
    lambda: select(GradeScale).order_by(GradeScale.min_percentage.desc()),
)  # fmt: skip
