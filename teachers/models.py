from django.conf import settings
from django.db import models
from django.utils import timezone


class TeacherProfile(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="teacher_profile",
    )
    employee_id = models.CharField(max_length=30, unique=True)
    qualification = models.CharField(max_length=150, blank=True)
    joining_date = models.DateField(default=timezone.localdate)
    address = models.TextField(blank=True)
    photo = models.ImageField(upload_to="teacher_photos/", blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["employee_id"]

    def __str__(self):
        return f"{self.user.display_name} ({self.employee_id})"

    @property
    def full_name(self):
        return self.user.display_name
