import csv

from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Count
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse

from academics.models import AcademicYear, ClassRoom, Enrollment, Section, TeachingAssignment
from accounts.decorators import admin_required, role_required
from accounts.models import User
from students.models import StudentProfile

from .forms import ExamForm, ExamSubjectForm, MarkRowForm
from .models import Exam, ExamSubject, Mark
from .services import exam_result_rows


def _is_admin(user):
    return user.is_superuser or user.role == User.Role.ADMIN


def _teacher_assignments(user):
    profile = getattr(user, "teacher_profile", None)
    if not profile:
        return TeachingAssignment.objects.none()
    return TeachingAssignment.objects.filter(teacher=profile)


def _student_enrollments(user):
    profile = getattr(user, "student_profile", None)
    if not profile:
        return Enrollment.objects.none()
    return Enrollment.objects.filter(student=profile).select_related(
        "academic_year", "classroom", "section"
    )


def _teacher_exams(user):
    exam_ids = set()
    for assignment in _teacher_assignments(user):
        exam_ids.update(
            ExamSubject.objects.filter(
                exam__academic_year_id=assignment.academic_year_id,
                classroom_id=assignment.classroom_id,
                section_id=assignment.section_id,
                subject_id=assignment.subject_id,
            ).values_list("exam_id", flat=True)
        )
    return Exam.objects.filter(pk__in=exam_ids).select_related("academic_year")


def _student_exams(user):
    exam_ids = set()
    for enrollment in _student_enrollments(user):
        exam_ids.update(
            ExamSubject.objects.filter(
                exam__is_published=True,
                exam__academic_year_id=enrollment.academic_year_id,
                classroom_id=enrollment.classroom_id,
                section_id=enrollment.section_id,
            ).values_list("exam_id", flat=True)
        )
    return Exam.objects.filter(pk__in=exam_ids, is_published=True).select_related(
        "academic_year"
    )


def _teacher_has_access(user, exam, classroom=None, section=None, subject=None):
    assignments = _teacher_assignments(user).filter(
        academic_year=exam.academic_year
    )
    if classroom:
        assignments = assignments.filter(classroom=classroom)
    if section:
        assignments = assignments.filter(section=section)
    if subject:
        assignments = assignments.filter(subject=subject)
    return assignments.exists()


def _teacher_can_access_exam(user, exam):
    return ExamSubject.objects.filter(exam=exam).filter(
        pk__in=[
            exam_subject.pk
            for exam_subject in ExamSubject.objects.filter(exam=exam)
            if _teacher_has_access(
                user,
                exam,
                exam_subject.classroom,
                exam_subject.section,
                exam_subject.subject,
            )
        ]
    ).exists()


def _teacher_can_access_exam_subject(user, exam_subject):
    return _teacher_has_access(
        user,
        exam_subject.exam,
        exam_subject.classroom,
        exam_subject.section,
        exam_subject.subject,
    )


def _student_has_access(user, exam):
    return _student_exams(user).filter(pk=exam.pk).exists()


def _scoped_exam_subjects(user, exam):
    exam_subjects = exam.exam_subjects.select_related(
        "classroom", "section", "subject"
    )
    if _is_admin(user):
        return exam_subjects
    if user.role == User.Role.TEACHER:
        ids = [
            item.pk
            for item in exam_subjects
            if _teacher_can_access_exam_subject(user, item)
        ]
        return exam_subjects.filter(pk__in=ids)
    enrollment_pairs = set(
        _student_enrollments(user)
        .filter(academic_year=exam.academic_year)
        .values_list("classroom_id", "section_id")
    )
    ids = [
        item.pk
        for item in exam_subjects
        if (item.classroom_id, item.section_id) in enrollment_pairs
    ]
    return exam_subjects.filter(pk__in=ids)


def _exam_options(user):
    if _is_admin(user):
        return Exam.objects.select_related("academic_year").all()
    if user.role == User.Role.TEACHER:
        return _teacher_exams(user)
    return _student_exams(user)


@role_required(User.Role.ADMIN, User.Role.TEACHER, User.Role.STUDENT)
def exam_list(request):
    exams = _exam_options(request.user)
    if _is_admin(request.user):
        exams = exams.annotate(subject_count=Count("exam_subjects"))
    page_obj = Paginator(exams, 20).get_page(request.GET.get("page"))
    return render(
        request,
        "examinations/exam_list.html",
        {
            "page_obj": page_obj,
            "exams": page_obj,
            "is_admin": _is_admin(request.user),
            "student_profile": getattr(request.user, "student_profile", None),
        },
    )


@admin_required
def exam_create(request):
    form = ExamForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        exam = form.save()
        messages.success(request, f"Exam {exam.name} created.")
        return redirect("examinations:exam_detail", pk=exam.pk)
    return render(
        request,
        "examinations/exam_form.html",
        {"form": form, "title": "Create exam"},
    )


@admin_required
def exam_update(request, pk):
    exam = get_object_or_404(Exam, pk=pk)
    form = ExamForm(request.POST or None, instance=exam)
    if request.method == "POST" and form.is_valid():
        exam = form.save()
        messages.success(request, "Exam updated.")
        return redirect("examinations:exam_detail", pk=exam.pk)
    return render(
        request,
        "examinations/exam_form.html",
        {"form": form, "title": "Edit exam", "exam": exam},
    )


@admin_required
def exam_delete(request, pk):
    exam = get_object_or_404(Exam, pk=pk)
    if request.method == "POST":
        exam.delete()
        messages.success(request, "Exam deleted.")
        return redirect("examinations:exam_list")
    return render(
        request,
        "examinations/confirm_delete.html",
        {"object": exam, "title": "Delete exam"},
    )


@role_required(User.Role.ADMIN, User.Role.TEACHER, User.Role.STUDENT)
def exam_detail(request, pk):
    exam = get_object_or_404(Exam.objects.select_related("academic_year"), pk=pk)
    if not _is_admin(request.user):
        if request.user.role == User.Role.TEACHER:
            if not _teacher_can_access_exam(request.user, exam):
                raise PermissionDenied
        elif not _student_has_access(request.user, exam):
            raise PermissionDenied

    exam_subjects = _scoped_exam_subjects(request.user, exam)
    return render(
        request,
        "examinations/exam_detail.html",
        {
            "exam": exam,
            "exam_subjects": exam_subjects,
            "is_admin": _is_admin(request.user),
            "is_teacher": request.user.role == User.Role.TEACHER,
            "student_profile": getattr(request.user, "student_profile", None),
        },
    )


@admin_required
def exam_subject_create(request, exam_pk):
    exam = get_object_or_404(Exam, pk=exam_pk)
    form = ExamSubjectForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        exam_subject = form.save(commit=False)
        exam_subject.exam = exam
        exam_subject.save()
        messages.success(request, "Exam subject added.")
        return redirect("examinations:exam_detail", pk=exam.pk)
    return render(
        request,
        "examinations/exam_subject_form.html",
        {"form": form, "exam": exam, "title": "Add exam subject"},
    )


@admin_required
def exam_subject_update(request, pk):
    exam_subject = get_object_or_404(
        ExamSubject.objects.select_related("exam"), pk=pk
    )
    form = ExamSubjectForm(request.POST or None, instance=exam_subject)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Exam subject updated.")
        return redirect("examinations:exam_detail", pk=exam_subject.exam_id)
    return render(
        request,
        "examinations/exam_subject_form.html",
        {
            "form": form,
            "exam": exam_subject.exam,
            "exam_subject": exam_subject,
            "title": "Edit exam subject",
        },
    )


@admin_required
def exam_subject_delete(request, pk):
    exam_subject = get_object_or_404(
        ExamSubject.objects.select_related("exam"), pk=pk
    )
    exam_pk = exam_subject.exam_id
    if request.method == "POST":
        exam_subject.delete()
        messages.success(request, "Exam subject deleted.")
        return redirect("examinations:exam_detail", pk=exam_pk)
    return render(
        request,
        "examinations/confirm_delete.html",
        {"object": exam_subject, "title": "Delete exam subject"},
    )


@role_required(User.Role.ADMIN, User.Role.TEACHER)
def marks_entry(request):
    exams = _exam_options(request.user)
    year_id = request.POST.get("academic_year") or request.GET.get("academic_year", "")
    exam_id = request.POST.get("exam") or request.GET.get("exam", "")
    classroom_id = (
        request.POST.get("classroom") or request.GET.get("classroom", "")
    )
    section_id = request.POST.get("section") or request.GET.get("section", "")
    subject_id = request.POST.get("subject") or request.GET.get("subject", "")

    exam_subjects = ExamSubject.objects.none()
    if exam_id:
        exam_subjects = ExamSubject.objects.filter(exam_id=exam_id)
        if _is_admin(request.user):
            pass
        else:
            exam = Exam.objects.filter(pk=exam_id).first()
            if not exam:
                raise PermissionDenied
            exam_subjects = _scoped_exam_subjects(request.user, exam)
        if classroom_id:
            exam_subjects = exam_subjects.filter(classroom_id=classroom_id)
        if section_id:
            exam_subjects = exam_subjects.filter(section_id=section_id)
        if subject_id:
            exam_subjects = exam_subjects.filter(subject_id=subject_id)
        exam_subjects = exam_subjects.select_related(
            "subject", "classroom", "section"
        ).order_by("classroom__name", "section__name", "subject__name")

    exam_subject = None
    enrollments = Enrollment.objects.none()
    rows = []
    if exam_id and classroom_id and section_id and subject_id:
        exam_subject = exam_subjects.first()
        if not exam_subject:
            raise PermissionDenied
        if not _is_admin(request.user) and not _teacher_can_access_exam_subject(
            request.user, exam_subject
        ):
            raise PermissionDenied
        enrollments = Enrollment.objects.select_related("student__user").filter(
            academic_year=exam_subject.exam.academic_year,
            classroom=exam_subject.classroom,
            section=exam_subject.section,
        ).order_by("roll_number")
        existing = {
            mark.enrollment_id: mark
            for mark in Mark.objects.filter(
                exam_subject=exam_subject, enrollment__in=enrollments
            )
        }
        if request.method == "POST":
            collected = []
            all_valid = True
            for enrollment in enrollments:
                form = MarkRowForm(
                    request.POST,
                    prefix=f"m{enrollment.pk}",
                    max_marks=exam_subject.max_marks,
                )
                if form.is_valid():
                    collected.append((enrollment, form.cleaned_data))
                else:
                    all_valid = False
                rows.append({"enrollment": enrollment, "form": form})
            if all_valid:
                with transaction.atomic():
                    for enrollment, data in collected:
                        if data["is_absent"]:
                            Mark.objects.update_or_create(
                                exam_subject=exam_subject,
                                enrollment=enrollment,
                                defaults={
                                    "marks_obtained": None,
                                    "is_absent": True,
                                },
                            )
                        elif data["marks"] is not None:
                            Mark.objects.update_or_create(
                                exam_subject=exam_subject,
                                enrollment=enrollment,
                                defaults={
                                    "marks_obtained": data["marks"],
                                    "is_absent": False,
                                },
                            )
                messages.success(request, "Marks saved.")
                url = reverse("examinations:marks_entry")
                return redirect(
                    f"{url}?exam={exam_id}&classroom={classroom_id}"
                    f"&section={section_id}&subject={subject_id}"
                )
        else:
            for enrollment in enrollments:
                mark = existing.get(enrollment.pk)
                form = MarkRowForm(
                    prefix=f"m{enrollment.pk}",
                    max_marks=exam_subject.max_marks,
                    initial={
                        "marks": mark.marks_obtained if mark and not mark.is_absent else None,
                        "is_absent": mark.is_absent if mark else False,
                    },
                )
                rows.append(
                    {"enrollment": enrollment, "form": form, "mark": mark}
                )

    years = AcademicYear.objects.order_by("-start_date")
    classrooms = ClassRoom.objects.order_by("name")
    sections = Section.objects.select_related("classroom").order_by(
        "classroom__name", "name"
    )
    subjects = (
        ExamSubject.objects.filter(exam_id=exam_id)
        if exam_id
        else ExamSubject.objects.none()
    )
    if not _is_admin(request.user) and exam_id:
        exam = exams.filter(pk=exam_id).first()
        subjects = _scoped_exam_subjects(request.user, exam) if exam else subjects
    if classroom_id:
        subjects = subjects.filter(classroom_id=classroom_id)
    if section_id:
        subjects = subjects.filter(section_id=section_id)
    subjects = subjects.select_related("subject", "classroom", "section")

    return render(
        request,
        "examinations/marks_entry.html",
        {
            "exams": exams,
            "years": years,
            "classrooms": classrooms,
            "sections": sections,
            "subjects": subjects,
            "year_id": year_id,
            "exam_id": exam_id,
            "classroom_id": classroom_id,
            "section_id": section_id,
            "subject_id": subject_id,
            "exam_subject": exam_subject,
            "enrollments": enrollments,
            "rows": rows,
        },
    )


def _results_context(request):
    exams = _exam_options(request.user)
    exam_id = request.GET.get("exam", "")
    classroom_id = request.GET.get("classroom", "")
    section_id = request.GET.get("section", "")
    exam = exams.filter(pk=exam_id).first() if exam_id else None
    if exam_id and not exam:
        raise PermissionDenied
    if exam and not _is_admin(request.user):
        if not _teacher_can_access_exam(request.user, exam):
            raise PermissionDenied
    if exam and classroom_id and section_id:
        if not _is_admin(request.user) and not _teacher_has_access(
            request.user, exam, classroom=classroom_id, section=section_id
        ):
            raise PermissionDenied

    rows = []
    if exam and classroom_id and section_id:
        rows = exam_result_rows(exam, classroom_id, section_id)
    return {
        "exams": exams,
        "exam": exam,
        "exam_id": exam_id,
        "classroom_id": classroom_id,
        "section_id": section_id,
        "classrooms": ClassRoom.objects.order_by("name"),
        "sections": Section.objects.select_related("classroom").order_by(
            "classroom__name", "name"
        ),
        "rows": rows,
    }


@role_required(User.Role.ADMIN, User.Role.TEACHER)
def exam_results(request):
    return render(
        request, "examinations/exam_results.html", _results_context(request)
    )


@role_required(User.Role.ADMIN, User.Role.TEACHER)
def exam_results_export(request):
    data = _results_context(request)
    response = HttpResponse(content_type="text/csv")
    response["Content-Disposition"] = 'attachment; filename="exam-results.csv"'
    writer = csv.writer(response)
    writer.writerow(
        [
            "Admission number",
            "Student",
            "Class",
            "Section",
            "Roll",
            "Total",
            "Maximum",
            "Percentage",
            "Grade",
            "Outcome",
        ]
    )
    for row in data["rows"]:
        enrollment = row["enrollment"]
        writer.writerow(
            [
                enrollment.student.admission_number,
                enrollment.student.full_name,
                enrollment.classroom.name,
                enrollment.section.name,
                enrollment.roll_number,
                row["total"],
                row["max_total"],
                row["percentage"],
                row["grade"]["grade"],
                row["outcome"],
            ]
        )
    return response


@role_required(User.Role.STUDENT)
def student_results(request):
    return render(
        request,
        "examinations/student_results.html",
        {
            "exams": _student_exams(request.user),
            "student_profile": getattr(request.user, "student_profile", None),
        },
    )


@role_required(User.Role.ADMIN, User.Role.TEACHER, User.Role.STUDENT)
def report_card(request, exam_pk, student_pk):
    exam = get_object_or_404(Exam.objects.select_related("academic_year"), pk=exam_pk)
    student = get_object_or_404(
        StudentProfile.objects.select_related("user"), pk=student_pk
    )
    if not _is_admin(request.user):
        if request.user.role == User.Role.STUDENT:
            if getattr(request.user, "student_profile", None) != student:
                raise PermissionDenied
            if not _student_has_access(request.user, exam):
                raise PermissionDenied
        elif not _teacher_can_access_exam(request.user, exam):
            raise PermissionDenied
        enrollment = (
            student.enrollments.filter(academic_year=exam.academic_year)
            .select_related("classroom", "section")
            .first()
        )
        if not enrollment:
            raise PermissionDenied
        if request.user.role == User.Role.TEACHER and not _teacher_has_access(
            request.user,
            exam,
            classroom=enrollment.classroom,
            section=enrollment.section,
        ):
            raise PermissionDenied

    enrollment = (
        student.enrollments.filter(academic_year=exam.academic_year)
        .select_related("academic_year", "classroom", "section")
        .first()
    )
    rows = (
        exam_result_rows(
            exam,
            classroom=enrollment.classroom,
            section=enrollment.section,
            student=student,
        )
        if enrollment
        else []
    )
    return render(
        request,
        "examinations/report_card.html",
        {
            "exam": exam,
            "student": student,
            "enrollment": enrollment,
            "result": rows[0] if rows else None,
        },
    )
