from django.contrib import admin

from .models import Exam, ExamSubject, GradeScale, Mark


@admin.register(GradeScale)
class GradeScaleAdmin(admin.ModelAdmin):
    list_display = ("name", "grade", "min_percentage", "max_percentage", "grade_point")
    ordering = ("-min_percentage",)
    search_fields = ("name", "grade")


@admin.register(Exam)
class ExamAdmin(admin.ModelAdmin):
    list_display = ("name", "academic_year", "start_date", "end_date", "is_published")
    list_filter = ("academic_year", "is_published")
    search_fields = ("name", "academic_year__name")
    autocomplete_fields = ("academic_year",)


@admin.register(ExamSubject)
class ExamSubjectAdmin(admin.ModelAdmin):
    list_display = (
        "exam",
        "classroom",
        "section",
        "subject",
        "max_marks",
        "pass_marks",
    )
    list_filter = ("exam", "classroom", "section", "subject")
    search_fields = (
        "exam__name",
        "classroom__name",
        "section__name",
        "subject__name",
        "subject__code",
    )
    autocomplete_fields = ("exam", "classroom", "section", "subject")


@admin.register(Mark)
class MarkAdmin(admin.ModelAdmin):
    list_display = ("enrollment", "exam_subject", "marks_obtained", "is_absent")
    list_filter = ("is_absent", "exam_subject__exam", "exam_subject__subject")
    search_fields = (
        "enrollment__student__admission_number",
        "enrollment__student__user__first_name",
        "enrollment__student__user__last_name",
        "exam_subject__exam__name",
        "exam_subject__subject__name",
    )
    autocomplete_fields = ("exam_subject", "enrollment")
