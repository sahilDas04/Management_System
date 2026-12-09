import csv

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db.models import Prefetch, Q
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from accounts.decorators import admin_required, role_required
from accounts.models import User
from academics.models import (
    AcademicYear,
    ClassRoom,
    Enrollment,
    Section,
    TeachingAssignment,
)

from .forms import StudentForm, StudentSelfForm
from .models import StudentProfile


def _student_queryset():
    return StudentProfile.objects.select_related("user").prefetch_related(
        Prefetch(
            "enrollments",
            queryset=Enrollment.objects.select_related(
                "academic_year", "classroom", "section"
            ),
        )
    )


def _teacher_can_view_student(user, student):
    profile = getattr(user, "teacher_profile", None)
    if not profile:
        return False
    assignments = TeachingAssignment.objects.filter(teacher=profile).values_list(
        "academic_year_id", "classroom_id", "section_id"
    )
    assignment_keys = set(assignments)
    enrollment_keys = student.enrollments.values_list(
        "academic_year_id", "classroom_id", "section_id"
    )
    return any(key in assignment_keys for key in enrollment_keys)


@role_required(User.Role.ADMIN, User.Role.TEACHER)
def student_list(request):
    query = request.GET.get("q", "").strip()
    status = request.GET.get("status", "")
    year_id = request.GET.get("year", "")
    classroom_id = request.GET.get("classroom", "")
    section_id = request.GET.get("section", "")
    sort = request.GET.get("sort", "name")
    can_manage = request.user.is_superuser or request.user.role == User.Role.ADMIN

    students = _student_queryset()
    if not can_manage:
        profile = getattr(request.user, "teacher_profile", None)
        if not profile:
            students = students.none()
        else:
            assignment_q = None
            for assignment in profile.assignments.all():
                clause = Q(
                    enrollments__academic_year_id=assignment.academic_year_id,
                    enrollments__classroom_id=assignment.classroom_id,
                    enrollments__section_id=assignment.section_id,
                )
                assignment_q = clause if assignment_q is None else assignment_q | clause
            students = (
                students.filter(assignment_q)
                if assignment_q is not None
                else students.none()
            )
    if query:
        students = students.filter(
            Q(user__first_name__icontains=query)
            | Q(user__last_name__icontains=query)
            | Q(user__username__icontains=query)
            | Q(user__email__icontains=query)
            | Q(admission_number__icontains=query)
            | Q(enrollments__roll_number__icontains=query)
        )
    if status == "active":
        students = students.filter(user__is_active=True)
    elif status == "inactive":
        students = students.filter(user__is_active=False)
    if year_id:
        students = students.filter(enrollments__academic_year_id=year_id)
    if classroom_id:
        students = students.filter(enrollments__classroom_id=classroom_id)
    if section_id:
        students = students.filter(enrollments__section_id=section_id)
    sort_fields = {
        "name": "user__first_name",
        "admission": "admission_number",
        "class": "enrollments__classroom__name",
        "status": "user__is_active",
        "created": "created_at",
    }
    descending = sort.startswith("-")
    sort_field = sort_fields.get(sort.lstrip("-"), "user__first_name")
    ordering = f"-{sort_field}" if descending else sort_field
    students = students.distinct().order_by(ordering, "user__last_name")

    paginator = Paginator(students, 10)
    page_obj = paginator.get_page(request.GET.get("page"))

    context = {
        "page_obj": page_obj,
        "query": query,
        "status": status,
        "year_id": year_id,
        "classroom_id": classroom_id,
        "section_id": section_id,
        "sort": sort,
        "academic_years": AcademicYear.objects.order_by("-start_date"),
        "classrooms": ClassRoom.objects.order_by("name"),
        "sections": Section.objects.select_related("classroom").order_by(
            "classroom__name", "name"
        ),
        "can_manage": can_manage,
    }
    return render(request, "students/student_list.html", context)


@role_required(User.Role.ADMIN, User.Role.TEACHER)
def student_export(request):
    query = request.GET.get("q", "").strip()
    status = request.GET.get("status", "")
    year_id = request.GET.get("year", "")
    classroom_id = request.GET.get("classroom", "")
    section_id = request.GET.get("section", "")
    can_manage = request.user.is_superuser or request.user.role == User.Role.ADMIN

    students = _student_queryset()
    if not can_manage:
        profile = getattr(request.user, "teacher_profile", None)
        if not profile:
            students = students.none()
        else:
            assignment_q = None
            for assignment in profile.assignments.all():
                clause = Q(
                    enrollments__academic_year_id=assignment.academic_year_id,
                    enrollments__classroom_id=assignment.classroom_id,
                    enrollments__section_id=assignment.section_id,
                )
                assignment_q = clause if assignment_q is None else assignment_q | clause
            students = (
                students.filter(assignment_q)
                if assignment_q is not None
                else students.none()
            )
    if query:
        students = students.filter(
            Q(user__first_name__icontains=query)
            | Q(user__last_name__icontains=query)
            | Q(user__username__icontains=query)
            | Q(user__email__icontains=query)
            | Q(admission_number__icontains=query)
            | Q(enrollments__roll_number__icontains=query)
        )
    if status == "active":
        students = students.filter(user__is_active=True)
    elif status == "inactive":
        students = students.filter(user__is_active=False)
    if year_id:
        students = students.filter(enrollments__academic_year_id=year_id)
    if classroom_id:
        students = students.filter(enrollments__classroom_id=classroom_id)
    if section_id:
        students = students.filter(enrollments__section_id=section_id)
    students = students.distinct().order_by("user__first_name", "user__last_name")

    response = HttpResponse(content_type="text/csv")
    response["Content-Disposition"] = 'attachment; filename="students.csv"'
    writer = csv.writer(response)
    writer.writerow(
        [
            "Admission number",
            "First name",
            "Last name",
            "Email",
            "Phone",
            "Date of birth",
            "Guardian name",
            "Guardian phone",
            "Admission date",
            "Academic year",
            "Class",
            "Section",
            "Roll number",
            "Status",
        ]
    )
    for student in students:
        enrollments = list(student.enrollments.all())
        if not enrollments:
            enrollments = [None]
        for enrollment in enrollments:
            writer.writerow(
                [
                    student.admission_number,
                    student.user.first_name,
                    student.user.last_name,
                    student.user.email,
                    student.user.phone,
                    student.date_of_birth,
                    student.guardian_name,
                    student.guardian_phone,
                    student.admission_date,
                    enrollment.academic_year.name if enrollment else "",
                    enrollment.classroom.name if enrollment else "",
                    enrollment.section.name if enrollment else "",
                    enrollment.roll_number if enrollment else "",
                    "Active" if student.user.is_active else "Inactive",
                ]
            )
    return response


@login_required
def student_detail(request, pk):
    student = get_object_or_404(_student_queryset(), pk=pk)
    can_manage = request.user.is_superuser or request.user.role == "ADMIN"
    owns_profile = getattr(request.user, "student_profile", None) == student
    can_view_assigned = request.user.role == User.Role.TEACHER and _teacher_can_view_student(
        request.user, student
    )
    if not (can_manage or owns_profile or can_view_assigned):
        raise PermissionDenied
    return render(
        request,
        "students/student_detail.html",
        {"student": student, "can_manage": can_manage},
    )


@admin_required
def student_create(request):
    form = StudentForm(
        request.POST or None, request.FILES or None
    )
    if request.method == "POST" and form.is_valid():
        student = form.save()
        messages.success(request, f"Student {student.full_name} was created.")
        return redirect("students:student_detail", pk=student.pk)
    return render(
        request,
        "students/student_form.html",
        {"form": form, "title": "Add student"},
    )


@admin_required
def student_update(request, pk):
    student = get_object_or_404(StudentProfile.objects.select_related("user"), pk=pk)
    form = StudentForm(
        request.POST or None, request.FILES or None, profile=student
    )
    if request.method == "POST" and form.is_valid():
        student = form.save()
        messages.success(request, f"Student {student.full_name} was updated.")
        return redirect("students:student_detail", pk=student.pk)
    return render(
        request,
        "students/student_form.html",
        {"form": form, "title": "Edit student", "student": student},
    )


@role_required(User.Role.STUDENT)
def student_self_update(request):
    profile = get_object_or_404(
        StudentProfile.objects.select_related("user"), user=request.user
    )
    form = StudentSelfForm(
        request.POST or None, request.FILES or None, profile=profile
    )
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Your profile was updated.")
        return redirect("students:student_detail", pk=profile.pk)
    return render(
        request,
        "students/student_self_form.html",
        {"form": form, "student": profile},
    )


@admin_required
@require_POST
def student_toggle_active(request, pk):
    student = get_object_or_404(StudentProfile.objects.select_related("user"), pk=pk)
    student.user.is_active = not student.user.is_active
    student.user.save(update_fields=["is_active"])
    state = "activated" if student.user.is_active else "deactivated"
    messages.success(request, f"{student.full_name} was {state}.")
    return redirect("students:student_detail", pk=student.pk)
