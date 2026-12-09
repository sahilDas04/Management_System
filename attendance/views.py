import csv
from collections import defaultdict
from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.db.models import Q
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.dateparse import parse_date

from accounts.decorators import role_required
from accounts.models import User
from academics.models import AcademicYear, ClassRoom, Enrollment, Section, TeachingAssignment
from students.models import StudentProfile

from .forms import AttendanceRowForm
from .models import Attendance, attendance_percentage


def _is_admin(user):
    return user.is_superuser or user.role == User.Role.ADMIN


def _assignments_for(user):
    if _is_admin(user):
        return TeachingAssignment.objects.all()
    profile = getattr(user, "teacher_profile", None)
    if not profile:
        return TeachingAssignment.objects.none()
    return TeachingAssignment.objects.filter(teacher=profile)


def _options_for(user):
    assignments = _assignments_for(user)
    if _is_admin(user):
        years = AcademicYear.objects.order_by("-start_date")
        classrooms = ClassRoom.objects.order_by("name")
        sections = Section.objects.select_related("classroom").order_by(
            "classroom__name", "name"
        )
    else:
        years = AcademicYear.objects.filter(
            pk__in=assignments.values("academic_year_id")
        ).order_by("-start_date")
        classrooms = ClassRoom.objects.filter(
            pk__in=assignments.values("classroom_id")
        ).order_by("name")
        sections = Section.objects.filter(
            pk__in=assignments.values("section_id")
        ).select_related("classroom").order_by("classroom__name", "name")
    return years, classrooms, sections


def _can_mark(user, year_id, classroom_id, section_id):
    if _is_admin(user):
        return True
    profile = getattr(user, "teacher_profile", None)
    if not profile:
        return False
    return TeachingAssignment.objects.filter(
        teacher=profile,
        academic_year_id=year_id,
        classroom_id=classroom_id,
        section_id=section_id,
    ).exists()


def _scope_enrollments(user, enrollments):
    if _is_admin(user):
        return enrollments
    assignments = _assignments_for(user)
    scope = None
    for assignment in assignments:
        clause = Q(
            academic_year_id=assignment.academic_year_id,
            classroom_id=assignment.classroom_id,
            section_id=assignment.section_id,
        )
        scope = clause if scope is None else scope | clause
    return enrollments.filter(scope) if scope is not None else enrollments.none()


def _teacher_can_view_student(user, student):
    if _is_admin(user):
        return True
    profile = getattr(user, "teacher_profile", None)
    if not profile:
        return False
    assignment_keys = set(
        TeachingAssignment.objects.filter(teacher=profile).values_list(
            "academic_year_id", "classroom_id", "section_id"
        )
    )
    enrollment_keys = student.enrollments.values_list(
        "academic_year_id", "classroom_id", "section_id"
    )
    return any(key in assignment_keys for key in enrollment_keys)


@role_required(User.Role.ADMIN, User.Role.TEACHER)
def attendance_mark(request):
    years, classrooms, sections = _options_for(request.user)
    year_id = request.POST.get("academic_year") or request.GET.get("academic_year", "")
    classroom_id = request.POST.get("classroom") or request.GET.get("classroom", "")
    section_id = request.POST.get("section") or request.GET.get("section", "")
    date_value = request.POST.get("date") or request.GET.get("date", "")
    selected_date = parse_date(date_value) if date_value else timezone.localdate()
    if selected_date is None:
        selected_date = timezone.localdate()

    rows = []
    enrollments = Enrollment.objects.none()
    filters_selected = bool(year_id and classroom_id and section_id)
    if filters_selected:
        if not _can_mark(request.user, year_id, classroom_id, section_id):
            raise PermissionDenied("You are not assigned to this class.")
        enrollments = (
            Enrollment.objects.select_related("student__user")
            .filter(
                academic_year_id=year_id,
                classroom_id=classroom_id,
                section_id=section_id,
            )
            .order_by("roll_number")
        )
        existing = {
            item.enrollment_id: item
            for item in Attendance.objects.filter(
                enrollment__in=enrollments, date=selected_date
            )
        }

        if request.method == "POST":
            if selected_date > timezone.localdate():
                messages.error(request, "Attendance cannot be marked for a future date.")
            else:
                collected = []
                all_valid = True
                for enrollment in enrollments:
                    form = AttendanceRowForm(
                        request.POST, prefix=f"e{enrollment.pk}"
                    )
                    if form.is_valid():
                        collected.append((enrollment, form.cleaned_data))
                    else:
                        all_valid = False
                    rows.append({"enrollment": enrollment, "form": form})
                if all_valid and collected:
                    with transaction.atomic():
                        for enrollment, data in collected:
                            Attendance.objects.update_or_create(
                                enrollment=enrollment,
                                date=selected_date,
                                defaults={
                                    "status": data["status"],
                                    "remarks": data["remarks"],
                                    "marked_by": request.user,
                                },
                            )
                    messages.success(
                        request,
                        f"Attendance saved for {len(collected)} students on {selected_date}.",
                    )
                    url = reverse("attendance:attendance_mark")
                    return redirect(
                        f"{url}?academic_year={year_id}&classroom={classroom_id}"
                        f"&section={section_id}&date={selected_date}"
                    )
        else:
            for enrollment in enrollments:
                record = existing.get(enrollment.pk)
                form = AttendanceRowForm(
                    prefix=f"e{enrollment.pk}",
                    initial={
                        "status": record.status if record else Attendance.Status.PRESENT,
                        "remarks": record.remarks if record else "",
                    },
                )
                rows.append(
                    {
                        "enrollment": enrollment,
                        "form": form,
                        "record": record,
                    }
                )

    return render(
        request,
        "attendance/attendance_mark.html",
        {
            "years": years,
            "classrooms": classrooms,
            "sections": sections,
            "rows": rows,
            "year_id": year_id,
            "classroom_id": classroom_id,
            "section_id": section_id,
            "selected_date": selected_date,
            "filters_selected": filters_selected,
            "enrollment_count": enrollments.count() if filters_selected else 0,
        },
    )


def _report_data(request):
    enrollments = Enrollment.objects.select_related(
        "student__user", "academic_year", "classroom", "section"
    )
    year_id = request.GET.get("academic_year", "")
    classroom_id = request.GET.get("classroom", "")
    section_id = request.GET.get("section", "")
    start_value = request.GET.get("start_date", "")
    end_value = request.GET.get("end_date", "")
    start_date = parse_date(start_value) if start_value else None
    end_date = parse_date(end_value) if end_value else None
    if not start_date:
        start_date = timezone.localdate().replace(day=1)
    if not end_date:
        end_date = timezone.localdate()

    if year_id:
        enrollments = enrollments.filter(academic_year_id=year_id)
    if classroom_id:
        enrollments = enrollments.filter(classroom_id=classroom_id)
    if section_id:
        enrollments = enrollments.filter(section_id=section_id)
    enrollments = _scope_enrollments(request.user, enrollments).order_by(
        "classroom__name", "section__name", "roll_number"
    )

    records = Attendance.objects.filter(
        enrollment__in=enrollments, date__range=(start_date, end_date)
    ).values("enrollment_id", "status")
    counts = defaultdict(lambda: defaultdict(int))
    for record in records:
        counts[record["enrollment_id"]][record["status"]] += 1

    rows = []
    totals = defaultdict(int)
    for enrollment in enrollments:
        values = counts.get(enrollment.pk, {})
        present = values.get(Attendance.Status.PRESENT, 0)
        absent = values.get(Attendance.Status.ABSENT, 0)
        late = values.get(Attendance.Status.LATE, 0)
        leave = values.get(Attendance.Status.LEAVE, 0)
        total = present + absent + late + leave
        row = {
            "enrollment": enrollment,
            "present": present,
            "absent": absent,
            "late": late,
            "leave": leave,
            "total": total,
            "percentage": attendance_percentage(present, late, total),
        }
        rows.append(row)
        for key in ("present", "absent", "late", "leave", "total"):
            totals[key] += row[key]

    years, classrooms, sections = _options_for(request.user)
    return {
        "rows": rows,
        "totals": totals,
        "years": years,
        "classrooms": classrooms,
        "sections": sections,
        "year_id": year_id,
        "classroom_id": classroom_id,
        "section_id": section_id,
        "start_date": start_date,
        "end_date": end_date,
    }


@role_required(User.Role.ADMIN, User.Role.TEACHER)
def attendance_register(request):
    return render(
        request, "attendance/attendance_register.html", _report_data(request)
    )


@role_required(User.Role.ADMIN, User.Role.TEACHER)
def attendance_export(request):
    data = _report_data(request)
    response = HttpResponse(content_type="text/csv")
    response["Content-Disposition"] = 'attachment; filename="attendance-report.csv"'
    writer = csv.writer(response)
    writer.writerow(
        [
            "Admission number",
            "Student",
            "Academic year",
            "Class",
            "Section",
            "Roll",
            "Present",
            "Absent",
            "Late",
            "Leave",
            "Total",
            "Percentage",
        ]
    )
    for row in data["rows"]:
        enrollment = row["enrollment"]
        writer.writerow(
            [
                enrollment.student.admission_number,
                enrollment.student.full_name,
                enrollment.academic_year.name,
                enrollment.classroom.name,
                enrollment.section.name,
                enrollment.roll_number,
                row["present"],
                row["absent"],
                row["late"],
                row["leave"],
                row["total"],
                row["percentage"],
            ]
        )
    return response


@role_required(User.Role.ADMIN, User.Role.TEACHER, User.Role.STUDENT)
def attendance_student(request, pk):
    student = get_object_or_404(StudentProfile.objects.select_related("user"), pk=pk)
    owns_profile = getattr(request.user, "student_profile", None) == student
    if not (_is_admin(request.user) or owns_profile or _teacher_can_view_student(request.user, student)):
        raise PermissionDenied("You cannot view this attendance history.")

    enrollments = student.enrollments.select_related(
        "academic_year", "classroom", "section"
    )
    year_id = request.GET.get("academic_year", "")
    if year_id:
        enrollments = enrollments.filter(academic_year_id=year_id)
    records = Attendance.objects.filter(
        enrollment__in=enrollments
    ).select_related("enrollment__academic_year", "enrollment__classroom")
    start_value = request.GET.get("start_date", "")
    end_value = request.GET.get("end_date", "")
    if start_value:
        records = records.filter(date__gte=parse_date(start_value))
    if end_value:
        records = records.filter(date__lte=parse_date(end_value))

    totals = defaultdict(int)
    for record in records:
        totals[record.status] += 1
    total = sum(totals.values())
    percentage = attendance_percentage(
        totals.get(Attendance.Status.PRESENT, 0),
        totals.get(Attendance.Status.LATE, 0),
        total,
    )
    return render(
        request,
        "attendance/attendance_student.html",
        {
            "student": student,
            "records": records,
            "totals": totals,
            "percentage": percentage,
            "years": AcademicYear.objects.order_by("-start_date"),
            "year_id": year_id,
            "start_date": start_value,
            "end_date": end_value,
        },
    )

