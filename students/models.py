from django.conf import settings
from django.db import models
from django.utils import timezone


class StudentProfile(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="student_profile",
    )
    admission_number = models.CharField(max_length=30, unique=True)
    date_of_birth = models.DateField(null=True, blank=True)
    address = models.TextField(blank=True)
    guardian_name = models.CharField(max_length=150, blank=True)
    guardian_phone = models.CharField(max_length=20, blank=True)
    photo = models.ImageField(upload_to="student_photos/", blank=True, null=True)
    admission_date = models.DateField(default=timezone.localdate)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["admission_number"]

    def __str__(self):
        return f"{self.user.display_name} ({self.admission_number})"

    @property
    def full_name(self):
        return self.user.display_name

    @property
    def current_enrollment(self):
        enrollments = list(self.enrollments.all())
        if not enrollments:
            return None
        for enrollment in enrollments:
            if enrollment.academic_year.is_current:
                return enrollment
        return max(enrollments, key=lambda item: item.academic_year.start_date)
