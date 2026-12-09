import uuid
from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone


class FeeType(models.Model):
    name = models.CharField(max_length=100, unique=True)
    description = models.TextField(blank=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class FeeStructure(models.Model):
    fee_type = models.ForeignKey(
        FeeType, on_delete=models.PROTECT, related_name="structures"
    )
    academic_year = models.ForeignKey(
        "academics.AcademicYear",
        on_delete=models.PROTECT,
        related_name="fee_structures",
    )
    classroom = models.ForeignKey(
        "academics.ClassRoom",
        on_delete=models.PROTECT,
        related_name="fee_structures",
    )
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    due_date = models.DateField()
    late_fee_amount = models.DecimalField(
        max_digits=10, decimal_places=2, default=Decimal("0.00")
    )
    late_fee_after_days = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["academic_year__start_date", "classroom__name", "fee_type__name"]
        constraints = [
            models.UniqueConstraint(
                fields=["fee_type", "academic_year", "classroom"],
                name="unique_fee_structure_per_class_year",
            )
        ]

    def __str__(self):
        return f"{self.fee_type} - {self.classroom} ({self.academic_year})"

    def clean(self):
        if self.amount is not None and self.amount <= 0:
            raise ValidationError({"amount": "Amount must be greater than zero."})


class StudentFee(models.Model):
    enrollment = models.ForeignKey(
        "academics.Enrollment", on_delete=models.PROTECT, related_name="fees"
    )
    fee_structure = models.ForeignKey(
        FeeStructure, on_delete=models.PROTECT, related_name="student_fees"
    )
    amount_due = models.DecimalField(max_digits=10, decimal_places=2)
    due_date = models.DateField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["due_date", "enrollment__student__user__first_name"]
        constraints = [
            models.UniqueConstraint(
                fields=["enrollment", "fee_structure"],
                name="unique_student_fee_assignment",
            )
        ]

    def __str__(self):
        return f"{self.enrollment.student.full_name} - {self.fee_structure.fee_type}"

    @property
    def student(self):
        return self.enrollment.student

    @property
    def academic_year(self):
        return self.fee_structure.academic_year

    @property
    def classroom(self):
        return self.fee_structure.classroom

    @property
    def paid_amount(self):
        if hasattr(self, "paid_total"):
            return self.paid_total or Decimal("0.00")
        return self.payments.aggregate(total=models.Sum("amount"))["total"] or Decimal("0.00")

    @property
    def balance(self):
        return self.amount_due - self.paid_amount

    @property
    def status(self):
        if self.balance <= 0:
            return "PAID"
        if self.due_date < timezone.localdate():
            return "OVERDUE"
        if self.paid_amount > 0:
            return "PARTIAL"
        return "PENDING"


class Payment(models.Model):
    class Method(models.TextChoices):
        CASH = "CASH", "Cash"
        CARD = "CARD", "Card"
        BANK = "BANK", "Bank transfer"
        ONLINE = "ONLINE", "Online"
        OTHER = "OTHER", "Other"

    student_fee = models.ForeignKey(
        StudentFee, on_delete=models.CASCADE, related_name="payments"
    )
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    payment_date = models.DateField(default=timezone.localdate)
    method = models.CharField(
        max_length=10, choices=Method.choices, default=Method.CASH
    )
    reference = models.CharField(max_length=100, blank=True)
    receipt_number = models.CharField(max_length=40, unique=True, blank=True)
    notes = models.TextField(blank=True)
    received_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="payments_received",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-payment_date", "-created_at"]

    def __str__(self):
        return f"{self.receipt_number} - {self.student_fee.enrollment.student.full_name}"

    def save(self, *args, **kwargs):
        if not self.receipt_number:
            self.receipt_number = f"RCPT-{uuid.uuid4().hex[:12].upper()}"
        super().save(*args, **kwargs)

    def clean(self):
        if self.amount is not None and self.amount <= 0:
            raise ValidationError({"amount": "Payment amount must be greater than zero."})
