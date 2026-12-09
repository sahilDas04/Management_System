from django.contrib import messages
from django.core.paginator import Paginator
from django.db.models import Count, ProtectedError
from django.shortcuts import get_object_or_404, redirect, render

from accounts.decorators import admin_required
from teachers.models import TeacherProfile

from .forms import (
    AcademicYearForm,
    ClassRoomForm,
    EnrollmentForm,
    SectionForm,
    SubjectForm,
    TeachingAssignmentForm,
)
from .models import (
    AcademicYear,
    ClassRoom,
    Enrollment,
    Section,
    Subject,
    TeachingAssignment,
)


def _delete(request, obj, redirect_name, label):
    try:
        obj.delete()
        messages.success(request, f"{label} was deleted.")
    except ProtectedError:
        messages.error(
            request,
            f"{label} cannot be deleted because other records depend on it.",
        )
    return redirect(redirect_name)


# Academic years


@admin_required
def academic_year_list(request):
    years = AcademicYear.objects.annotate(
        enrollment_count=Count("enrollments", distinct=True),
        assignment_count=Count("assignments", distinct=True),
    )
    return render(request, "academics/academic_year_list.html", {"years": years})


@admin_required
def academic_year_create(request):
    form = AcademicYearForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Academic year was created.")
        return redirect("academics:academic_year_list")
    return render(
        request,
        "academics/academic_year_form.html",
        {"form": form, "title": "Add academic year"},
    )


@admin_required
def academic_year_update(request, pk):
    year = get_object_or_404(AcademicYear, pk=pk)
    form = AcademicYearForm(request.POST or None, instance=year)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Academic year was updated.")
        return redirect("academics:academic_year_list")
    return render(
        request,
        "academics/academic_year_form.html",
        {"form": form, "title": "Edit academic year"},
    )


@admin_required
def academic_year_delete(request, pk):
    year = get_object_or_404(AcademicYear, pk=pk)
    if request.method == "POST":
        return _delete(request, year, "academics:academic_year_list", "Academic year")
    return redirect("academics:academic_year_list")


# Subjects


@admin_required
def subject_list(request):
    subjects = Subject.objects.annotate(
        assignment_count=Count("assignments", distinct=True),
        classroom_count=Count("classrooms", distinct=True),
    )
    return render(request, "academics/subject_list.html", {"subjects": subjects})


@admin_required
def subject_create(request):
    form = SubjectForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Subject was created.")
        return redirect("academics:subject_list")
    return render(
        request,
        "academics/subject_form.html",
        {"form": form, "title": "Add subject"},
    )


@admin_required
def subject_update(request, pk):
    subject = get_object_or_404(Subject, pk=pk)
    form = SubjectForm(request.POST or None, instance=subject)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Subject was updated.")
        return redirect("academics:subject_list")
    return render(
        request,
        "academics/subject_form.html",
        {"form": form, "title": "Edit subject"},
    )


@admin_required
def subject_delete(request, pk):
    subject = get_object_or_404(Subject, pk=pk)
    if request.method == "POST":
        return _delete(request, subject, "academics:subject_list", "Subject")
    return redirect("academics:subject_list")


# Classes


@admin_required
def classroom_list(request):
    classrooms = ClassRoom.objects.annotate(
        section_count=Count("sections", distinct=True),
        subject_count=Count("subjects", distinct=True),
        student_count=Count("enrollments", distinct=True),
    )
    return render(
        request, "academics/classroom_list.html", {"classrooms": classrooms}
    )


@admin_required
def classroom_detail(request, pk):
    classroom = get_object_or_404(
        ClassRoom.objects.prefetch_related("subjects", "sections"), pk=pk
    )
    year_id = request.GET.get("year", "")
    section_id = request.GET.get("section", "")
    enrollments = Enrollment.objects.select_related(
        "student__user", "academic_year", "classroom", "section"
    ).filter(classroom=classroom)
    if year_id:
        enrollments = enrollments.filter(academic_year_id=year_id)
    if section_id:
        enrollments = enrollments.filter(section_id=section_id)
    return render(
        request,
        "academics/classroom_detail.html",
        {
            "classroom": classroom,
            "enrollments": enrollments,
            "academic_years": AcademicYear.objects.order_by("-start_date"),
            "sections": classroom.sections.all(),
            "year_id": year_id,
            "section_id": section_id,
        },
    )


@admin_required
def classroom_create(request):
    form = ClassRoomForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Class was created.")
        return redirect("academics:classroom_list")
    return render(
        request,
        "academics/classroom_form.html",
        {"form": form, "title": "Add class"},
    )


@admin_required
def classroom_update(request, pk):
    classroom = get_object_or_404(ClassRoom, pk=pk)
    form = ClassRoomForm(request.POST or None, instance=classroom)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Class was updated.")
        return redirect("academics:classroom_list")
    return render(
        request,
        "academics/classroom_form.html",
        {"form": form, "title": "Edit class"},
    )


@admin_required
def classroom_delete(request, pk):
    classroom = get_object_or_404(ClassRoom, pk=pk)
    if request.method == "POST":
        return _delete(request, classroom, "academics:classroom_list", "Class")
    return redirect("academics:classroom_list")


# Sections


@admin_required
def section_list(request):
    sections = Section.objects.select_related("classroom").annotate(
        enrollment_count=Count("enrollments", distinct=True)
    )
    return render(request, "academics/section_list.html", {"sections": sections})


@admin_required
def section_create(request):
    form = SectionForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Section was created.")
        return redirect("academics:section_list")
    return render(
        request,
        "academics/section_form.html",
        {"form": form, "title": "Add section"},
    )


@admin_required
def section_update(request, pk):
    section = get_object_or_404(Section, pk=pk)
    form = SectionForm(request.POST or None, instance=section)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Section was updated.")
        return redirect("academics:section_list")
    return render(
        request,
        "academics/section_form.html",
        {"form": form, "title": "Edit section"},
    )


@admin_required
def section_delete(request, pk):
    section = get_object_or_404(Section, pk=pk)
    if request.method == "POST":
        return _delete(request, section, "academics:section_list", "Section")
    return redirect("academics:section_list")


# Enrollments


@admin_required
def enrollment_list(request):
    year_id = request.GET.get("year", "")
    classroom_id = request.GET.get("classroom", "")
    enrollments = Enrollment.objects.select_related(
        "student__user", "academic_year", "classroom", "section"
    )
    if year_id:
        enrollments = enrollments.filter(academic_year_id=year_id)
    if classroom_id:
        enrollments = enrollments.filter(classroom_id=classroom_id)
    paginator = Paginator(enrollments, 20)
    page_obj = paginator.get_page(request.GET.get("page"))
    return render(
        request,
        "academics/enrollment_list.html",
        {
            "page_obj": page_obj,
            "academic_years": AcademicYear.objects.order_by("-start_date"),
            "classrooms": ClassRoom.objects.order_by("name"),
            "year_id": year_id,
            "classroom_id": classroom_id,
        },
    )


@admin_required
def enrollment_create(request):
    form = EnrollmentForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Student was enrolled.")
        return redirect("academics:enrollment_list")
    return render(
        request,
        "academics/enrollment_form.html",
        {"form": form, "title": "Enroll student"},
    )


@admin_required
def enrollment_update(request, pk):
    enrollment = get_object_or_404(Enrollment, pk=pk)
    form = EnrollmentForm(request.POST or None, instance=enrollment)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Enrollment was updated.")
        return redirect("academics:enrollment_list")
    return render(
        request,
        "academics/enrollment_form.html",
        {"form": form, "title": "Edit enrollment"},
    )


@admin_required
def enrollment_delete(request, pk):
    enrollment = get_object_or_404(Enrollment, pk=pk)
    if request.method == "POST":
        return _delete(request, enrollment, "academics:enrollment_list", "Enrollment")
    return redirect("academics:enrollment_list")


# Teaching assignments


@admin_required
def assignment_list(request):
    year_id = request.GET.get("year", "")
    teacher_id = request.GET.get("teacher", "")
    assignments = TeachingAssignment.objects.select_related(
        "teacher__user", "subject", "academic_year", "classroom", "section"
    )
    if year_id:
        assignments = assignments.filter(academic_year_id=year_id)
    if teacher_id:
        assignments = assignments.filter(teacher_id=teacher_id)
    paginator = Paginator(assignments, 20)
    page_obj = paginator.get_page(request.GET.get("page"))
    return render(
        request,
        "academics/assignment_list.html",
        {
            "page_obj": page_obj,
            "academic_years": AcademicYear.objects.order_by("-start_date"),
            "teachers": TeacherProfile.objects.select_related("user").order_by(
                "user__first_name", "user__last_name"
            ),
            "year_id": year_id,
            "teacher_id": teacher_id,
        },
    )


@admin_required
def assignment_create(request):
    form = TeachingAssignmentForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Teaching assignment was created.")
        return redirect("academics:assignment_list")
    return render(
        request,
        "academics/assignment_form.html",
        {"form": form, "title": "Add teaching assignment"},
    )


@admin_required
def assignment_update(request, pk):
    assignment = get_object_or_404(TeachingAssignment, pk=pk)
    form = TeachingAssignmentForm(request.POST or None, instance=assignment)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Teaching assignment was updated.")
        return redirect("academics:assignment_list")
    return render(
        request,
        "academics/assignment_form.html",
        {"form": form, "title": "Edit teaching assignment"},
    )


@admin_required
def assignment_delete(request, pk):
    assignment = get_object_or_404(TeachingAssignment, pk=pk)
    if request.method == "POST":
        return _delete(
            request, assignment, "academics:assignment_list", "Teaching assignment"
        )
    return redirect("academics:assignment_list")
