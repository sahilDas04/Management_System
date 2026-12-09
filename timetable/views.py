from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render

from academics.models import AcademicYear, ClassRoom, Section
from accounts.decorators import admin_required, role_required
from accounts.models import User

from .forms import TimetableEntryForm
from .models import TimetableEntry


def _grid(entries):
    grouped = {choice.value: [] for choice in TimetableEntry.Day}
    for entry in entries:
        grouped[entry.day].append(entry)
    return [
        {
            "code": choice.value,
            "label": choice.label,
            "entries": sorted(grouped[choice.value], key=lambda item: item.start_time),
        }
        for choice in TimetableEntry.Day
    ]


def _filter_options():
    years = AcademicYear.objects.order_by("-start_date")
    classrooms = ClassRoom.objects.order_by("name")
    sections = Section.objects.select_related("classroom").order_by(
        "classroom__name", "name"
    )
    return years, classrooms, sections


@admin_required
def timetable_list(request):
    entries = TimetableEntry.objects.select_related(
        "academic_year", "classroom", "section", "subject", "teacher__user"
    )
    year_id = request.GET.get("academic_year", "")
    classroom_id = request.GET.get("classroom", "")
    section_id = request.GET.get("section", "")
    if year_id:
        entries = entries.filter(academic_year_id=year_id)
    if classroom_id:
        entries = entries.filter(classroom_id=classroom_id)
    if section_id:
        entries = entries.filter(section_id=section_id)
    years, classrooms, sections = _filter_options()
    return render(
        request,
        "timetable/weekly.html",
        {
            "grid": _grid(entries),
            "entry_count": entries.count(),
            "years": years,
            "classrooms": classrooms,
            "sections": sections,
            "year_id": year_id,
            "classroom_id": classroom_id,
            "section_id": section_id,
            "is_admin": True,
        },
    )


@role_required(User.Role.TEACHER)
def my_schedule(request):
    profile = getattr(request.user, "teacher_profile", None)
    entries = (
        TimetableEntry.objects.filter(teacher=profile)
        if profile
        else TimetableEntry.objects.none()
    )
    entries = entries.select_related(
        "academic_year", "classroom", "section", "subject", "teacher__user"
    )
    return render(
        request,
        "timetable/weekly.html",
        {"grid": _grid(entries), "is_admin": False, "entry_count": entries.count()},
    )


@role_required(User.Role.STUDENT)
def my_timetable(request):
    profile = getattr(request.user, "student_profile", None)
    enrollment = profile.current_enrollment if profile else None
    if enrollment:
        entries = TimetableEntry.objects.filter(
            academic_year=enrollment.academic_year,
            classroom=enrollment.classroom,
            section=enrollment.section,
        ).select_related(
            "academic_year", "classroom", "section", "subject", "teacher__user"
        )
    else:
        entries = TimetableEntry.objects.none()
    return render(
        request,
        "timetable/weekly.html",
        {
            "grid": _grid(entries),
            "is_admin": False,
            "enrollment": enrollment,
            "entry_count": entries.count(),
        },
    )


@admin_required
def entry_create(request):
    form = TimetableEntryForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Timetable entry created.")
        return redirect("timetable:timetable_list")
    return render(
        request,
        "timetable/entry_form.html",
        {"form": form, "title": "Add timetable entry"},
    )


@admin_required
def entry_update(request, pk):
    entry = get_object_or_404(TimetableEntry, pk=pk)
    form = TimetableEntryForm(request.POST or None, instance=entry)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Timetable entry updated.")
        return redirect("timetable:timetable_list")
    return render(
        request,
        "timetable/entry_form.html",
        {"form": form, "title": "Edit timetable entry", "entry": entry},
    )


@admin_required
def entry_delete(request, pk):
    entry = get_object_or_404(TimetableEntry, pk=pk)
    if request.method == "POST":
        entry.delete()
        messages.success(request, "Timetable entry deleted.")
        return redirect("timetable:timetable_list")
    return render(
        request,
        "timetable/confirm_delete.html",
        {"object": entry, "title": "Delete timetable entry"},
    )

