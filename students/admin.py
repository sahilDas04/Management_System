from django.contrib import admin

from .models import StudentProfile


@admin.register(StudentProfile)
class StudentProfileAdmin(admin.ModelAdmin):
    list_display = ("admission_number", "full_name", "user", "admission_date")
    search_fields = (
        "admission_number",
        "user__first_name",
        "user__last_name",
        "user__username",
        "user__email",
    )
    list_filter = ("user__is_active", "admission_date")
    autocomplete_fields = ("user",)
