from django.contrib import admin

from .models import FeeStructure, FeeType, Payment, StudentFee


@admin.register(FeeType)
class FeeTypeAdmin(admin.ModelAdmin):
    list_display = ("name", "description")
    search_fields = ("name",)


@admin.register(FeeStructure)
class FeeStructureAdmin(admin.ModelAdmin):
    list_display = (
        "fee_type",
        "academic_year",
        "classroom",
        "amount",
        "due_date",
        "late_fee_amount",
        "late_fee_after_days",
    )
    list_filter = ("academic_year", "classroom", "fee_type")
    search_fields = ("fee_type__name", "classroom__name", "academic_year__name")
    autocomplete_fields = ("fee_type", "academic_year", "classroom")


@admin.register(StudentFee)
class StudentFeeAdmin(admin.ModelAdmin):
    list_display = (
        "enrollment",
        "fee_structure",
        "amount_due",
        "due_date",
        "paid_amount",
        "status",
    )
    list_filter = ("fee_structure__fee_type", "fee_structure__academic_year", "due_date")
    search_fields = (
        "enrollment__student__admission_number",
        "enrollment__student__user__first_name",
        "enrollment__student__user__last_name",
    )
    autocomplete_fields = ("enrollment", "fee_structure")


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = (
        "receipt_number",
        "student_fee",
        "amount",
        "payment_date",
        "method",
        "reference",
    )
    list_filter = ("method", "payment_date")
    search_fields = (
        "receipt_number",
        "reference",
        "student_fee__enrollment__student__admission_number",
        "student_fee__enrollment__student__user__first_name",
        "student_fee__enrollment__student__user__last_name",
    )
    readonly_fields = ("receipt_number", "created_at")
    autocomplete_fields = ("student_fee", "received_by")
