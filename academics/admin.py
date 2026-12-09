from django.contrib import admin

from .models import (
    AcademicYear,
    ClassRoom,
    Enrollment,
    Section,
    Subject,
    TeachingAssignment,
)


@admin.register(AcademicYear)
class AcademicYearAdmin(admin.ModelAdmin):
    list_display = ("name", "start_date", "end_date", "is_current")
    list_filter = ("is_current",)
    search_fields = ("name",)


@admin.register(Subject)
class SubjectAdmin(admin.ModelAdmin):
    list_display = ("name", "code")
    search_fields = ("name", "code")


@admin.register(ClassRoom)
class ClassRoomAdmin(admin.ModelAdmin):
    list_display = ("name",)
    search_fields = ("name",)
    filter_horizontal = ("subjects",)


@admin.register(Section)
class SectionAdmin(admin.ModelAdmin):
    list_display = ("classroom", "name")
    list_filter = ("classroom",)
    search_fields = ("name", "classroom__name")


@admin.register(Enrollment)
class EnrollmentAdmin(admin.ModelAdmin):
    list_display = (
        "student",
        "academic_year",
        "classroom",
        "section",
        "roll_number",
    )
    list_filter = ("academic_year", "classroom", "section")
    search_fields = (
        "student__admission_number",
        "student__user__first_name",
        "student__user__last_name",
    )
    autocomplete_fields = ("student",)


@admin.register(TeachingAssignment)
class TeachingAssignmentAdmin(admin.ModelAdmin):
    list_display = (
        "teacher",
        "subject",
        "academic_year",
        "classroom",
        "section",
    )
    list_filter = ("academic_year", "classroom", "subject")
    search_fields = (
        "teacher__employee_id",
        "teacher__user__first_name",
        "teacher__user__last_name",
        "subject__name",
    )
    autocomplete_fields = ("teacher",)
