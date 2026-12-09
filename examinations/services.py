from collections import defaultdict
from decimal import Decimal

from academics.models import Enrollment

from .models import ExamSubject, Mark, grade_for_percentage


def exam_result_rows(exam, classroom=None, section=None, student=None):
    subjects = ExamSubject.objects.filter(exam=exam).select_related(
        "subject", "classroom", "section"
    )
    if classroom:
        subjects = subjects.filter(classroom=classroom)
    if section:
        subjects = subjects.filter(section=section)
    subjects = list(subjects)

    enrollments = Enrollment.objects.filter(academic_year=exam.academic_year).select_related(
        "student__user", "classroom", "section"
    )
    if classroom:
        enrollments = enrollments.filter(classroom=classroom)
    if section:
        enrollments = enrollments.filter(section=section)
    if student:
        enrollments = enrollments.filter(student=student)
    enrollments = enrollments.order_by("classroom__name", "section__name", "roll_number")

    subjects_by_class = defaultdict(list)
    for exam_subject in subjects:
        subjects_by_class[
            (exam_subject.classroom_id, exam_subject.section_id)
        ].append(exam_subject)

    marks = Mark.objects.filter(
        exam_subject__in=subjects, enrollment__in=enrollments
    ).select_related("exam_subject")
    mark_map = {
        (mark.exam_subject_id, mark.enrollment_id): mark for mark in marks
    }

    rows = []
    for enrollment in enrollments:
        exam_subjects = subjects_by_class.get(
            (enrollment.classroom_id, enrollment.section_id), []
        )
        if not exam_subjects:
            continue

        subject_rows = []
        total = Decimal("0")
        max_total = 0
        complete = True
        passed = True

        for exam_subject in exam_subjects:
            mark = mark_map.get((exam_subject.pk, enrollment.pk))
            max_total += exam_subject.max_marks
            if mark is None:
                complete = False
                passed = False
                subject_rows.append(
                    {
                        "exam_subject": exam_subject,
                        "marks": None,
                        "status": "Not entered",
                    }
                )
                continue
            if mark.is_absent:
                complete = False
                passed = False
                subject_rows.append(
                    {
                        "exam_subject": exam_subject,
                        "marks": None,
                        "status": "Absent",
                    }
                )
                continue
            if mark.marks_obtained is None:
                complete = False
                passed = False
                subject_rows.append(
                    {
                        "exam_subject": exam_subject,
                        "marks": None,
                        "status": "Pending",
                    }
                )
                continue
            total += mark.marks_obtained
            subject_passed = mark.marks_obtained >= exam_subject.pass_marks
            if not subject_passed:
                passed = False
            subject_rows.append(
                {
                    "exam_subject": exam_subject,
                    "marks": mark.marks_obtained,
                    "status": "Pass" if subject_passed else "Fail",
                }
            )

        percentage = (
            (float(total) / max_total) * 100 if max_total else 0
        )
        grade = grade_for_percentage(percentage)
        is_complete = complete and max_total > 0
        is_passed = passed and is_complete
        if not is_complete:
            outcome = "Incomplete"
        elif is_passed:
            outcome = "Pass"
        else:
            outcome = "Fail"

        rows.append(
            {
                "enrollment": enrollment,
                "student": enrollment.student,
                "subject_rows": subject_rows,
                "total": total,
                "max_total": max_total,
                "percentage": round(percentage, 2),
                "grade": grade,
                "is_complete": is_complete,
                "passed": is_passed,
                "outcome": outcome,
            }
        )
    return rows
