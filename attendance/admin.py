from django.contrib import admin

from .models import Attendance


@admin.register(Attendance)
class AttendanceAdmin(admin.ModelAdmin):
    list_display = ("enrollment", "date", "status", "marked_by")
    list_filter = ("status", "date", "enrollment__academic_year", "enrollment__classroom")
    search_fields = (
        "enrollment__student__admission_number",
        "enrollment__student__user__first_name",
        "enrollment__student__user__last_name",
    )
    autocomplete_fields = ("enrollment",)
