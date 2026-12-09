from django.conf import settings
from django.db import models


class Attendance(models.Model):
    class Status(models.TextChoices):
        PRESENT = "PRESENT", "Present"
        ABSENT = "ABSENT", "Absent"
        LATE = "LATE", "Late"
        LEAVE = "LEAVE", "On leave"

    enrollment = models.ForeignKey(
        "academics.Enrollment",
        on_delete=models.CASCADE,
        related_name="attendances",
    )
    date = models.DateField()
    status = models.CharField(
        max_length=10, choices=Status.choices, default=Status.PRESENT
    )
    remarks = models.CharField(max_length=200, blank=True)
    marked_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="marked_attendances",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-date", "enrollment__roll_number"]
        constraints = [
            models.UniqueConstraint(
                fields=["enrollment", "date"],
                name="unique_attendance_per_enrollment_day",
            )
        ]

    def __str__(self):
        return (
            f"{self.enrollment.student.full_name} - {self.date} - "
            f"{self.get_status_display()}"
        )


def attendance_percentage(present, late, total):
    """Present and late count as attended; leave remains in the denominator."""
    if not total:
        return 0.0
    return round((present + late) * 100 / total, 1)
