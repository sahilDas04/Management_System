from django.contrib import admin

from .models import TimetableEntry


@admin.register(TimetableEntry)
class TimetableEntryAdmin(admin.ModelAdmin):
    list_display = (
        "day",
        "start_time",
        "end_time",
        "classroom",
        "section",
        "subject",
        "teacher",
        "academic_year",
    )
    list_filter = ("day", "academic_year", "classroom", "subject", "teacher")
    search_fields = (
        "classroom__name",
        "section__name",
        "subject__name",
        "teacher__employee_id",
        "teacher__user__first_name",
        "teacher__user__last_name",
    )
    autocomplete_fields = (
        "academic_year",
        "classroom",
        "section",
        "subject",
        "teacher",
    )
