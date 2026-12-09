from django.contrib import admin

from .models import Notice


@admin.register(Notice)
class NoticeAdmin(admin.ModelAdmin):
    list_display = (
        "title",
        "audience",
        "classroom",
        "publish_date",
        "expiry_date",
        "is_published",
        "author",
    )
    list_filter = ("audience", "is_published", "publish_date", "classroom")
    search_fields = ("title", "description", "author__first_name", "author__last_name")
    autocomplete_fields = ("classroom", "author")
