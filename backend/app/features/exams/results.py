"""Exam result calculation."""

from collections import defaultdict
from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from ...shared.refs import enrollment_ref, student_ref
from ..academics.models import Enrollment
from .models import Exam, ExamSubject, GradeScale, Mark

DEFAULT_GRADES = [
    (90, "A+", Decimal("4.00")),
    (80, "A", Decimal("3.70")),
    (70, "B+", Decimal("3.30")),
    (60, "B", Decimal("3.00")),
    (50, "C", Decimal("2.00")),
    (40, "D", Decimal("1.00")),
    (0, "F", Decimal("0.00")),
]


def grade_for(percentage: Decimal, scales: list[GradeScale]) -> dict:
    """`scales` must be sorted by min_percentage, highest first."""
    for scale in scales:
        if scale.min_percentage <= percentage <= scale.max_percentage:
            return {"grade": scale.grade, "grade_point": scale.grade_point}
    for threshold, grade, point in DEFAULT_GRADES:
        if percentage >= threshold:
            return {"grade": grade, "grade_point": point}
    return {"grade": "F", "grade_point": Decimal(0)}


def exam_results(
    db: Session, exam: Exam, section_id: int | None = None, student_id: int | None = None
) -> list[dict]:
    """One row per enrolled student who had papers in this exam.

    A result is complete only when every paper has a mark; absences and missing
    marks leave it incomplete. Passing needs every paper at or above its pass mark.
    """
    papers_query = select(ExamSubject).where(ExamSubject.exam_id == exam.id)
    people_query = (
        select(Enrollment)
        .where(Enrollment.year_id == exam.year_id)
        .options(selectinload(Enrollment.student))
        .order_by(Enrollment.section_id, Enrollment.roll_number)
    )
    if section_id:
        papers_query = papers_query.where(ExamSubject.section_id == section_id)
        people_query = people_query.where(Enrollment.section_id == section_id)
    if student_id:
        people_query = people_query.where(Enrollment.student_id == student_id)

    papers = defaultdict(list)
    for paper in db.scalars(papers_query):
        papers[paper.section_id].append(paper)
    for group in papers.values():
        group.sort(key=lambda p: p.subject.name)
    marks = {
        (m.exam_subject_id, m.enrollment_id): m
        for m in db.scalars(
            select(Mark)
            .join(ExamSubject, ExamSubject.id == Mark.exam_subject_id)
            .where(ExamSubject.exam_id == exam.id)
        )
    }
    scales = list(db.scalars(select(GradeScale).order_by(GradeScale.min_percentage.desc())))

    rows = []
    for enrollment in db.scalars(people_query):
        group = papers.get(enrollment.section_id)
        if not group:
            continue
        total, maximum, complete, passed, subjects = Decimal(0), 0, True, True, []
        for paper in group:
            maximum += paper.max_marks
            mark = marks.get((paper.id, enrollment.id))
            obtained = mark.marks_obtained if mark and not mark.is_absent else None
            if obtained is None:
                complete = False
                status = "Absent" if mark and mark.is_absent else "Not entered"
            else:
                total += obtained
                status = "Pass" if obtained >= paper.pass_marks else "Fail"
                passed = passed and status == "Pass"
            subjects.append(
                {
                    "exam_subject_id": paper.id,
                    "subject": paper.subject.name,
                    "marks": obtained,
                    "max_marks": paper.max_marks,
                    "pass_marks": paper.pass_marks,
                    "status": status,
                }
            )
        if not complete and not student_id and not enrollment.student.user.is_active:
            if all(s["status"] == "Not entered" for s in subjects):
                continue
        percentage = (total * 100 / maximum).quantize(Decimal("0.01"), ROUND_HALF_UP)
        rows.append(
            {
                "enrollment": enrollment_ref(enrollment),
                "student": student_ref(enrollment.student),
                "subjects": subjects,
                "total": total,
                "max_total": maximum,
                "percentage": percentage,
                **grade_for(percentage, scales),
                "outcome": ("Pass" if passed else "Fail") if complete else "Incomplete",
            }
        )
    return rows


def add_positions(rows: list[dict]) -> None:
    """Rank complete results within their section; equal totals share a position."""
    by_section = defaultdict(list)
    for row in rows:
        row["position"] = None
        if row["outcome"] != "Incomplete":
            by_section[row["enrollment"]["section"]["id"]].append(row)
    for group in by_section.values():
        scores = sorted((r["percentage"] for r in group), reverse=True)
        for row in group:
            row["position"] = scores.index(row["percentage"]) + 1
