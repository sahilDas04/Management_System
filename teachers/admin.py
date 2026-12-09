from django.contrib import admin

from .models import TeacherProfile


@admin.register(TeacherProfile)
class TeacherProfileAdmin(admin.ModelAdmin):
    list_display = ("employee_id", "full_name", "user", "qualification", "joining_date")
    search_fields = (
        "employee_id",
        "user__first_name",
        "user__last_name",
        "user__username",
        "user__email",
        "qualification",
    )
    list_filter = ("user__is_active", "joining_date")
    autocomplete_fields = ("user",)
