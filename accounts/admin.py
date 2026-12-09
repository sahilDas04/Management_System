from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin

from .models import User


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    fieldsets = BaseUserAdmin.fieldsets + (
        ("Role and contact", {"fields": ("role", "phone", "can_publish_notices")}),
    )
    add_fieldsets = BaseUserAdmin.add_fieldsets + (
        ("Role and contact", {"fields": ("role", "phone", "can_publish_notices")}),
    )
    list_display = (
        "username",
        "email",
        "first_name",
        "last_name",
        "role",
        "is_active",
        "is_staff",
    )
    list_filter = ("role", "is_active", "is_staff")
    search_fields = ("username", "first_name", "last_name", "email")
