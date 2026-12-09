from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone


class Notice(models.Model):
    class Audience(models.TextChoices):
        ALL = "ALL", "Everyone"
        TEACHERS = "TEACHERS", "Teachers"
        STUDENTS = "STUDENTS", "Students"
        CLASS = "CLASS", "Specific class"

    title = models.CharField(max_length=200)
    description = models.TextField()
    publish_date = models.DateField(default=timezone.localdate)
    expiry_date = models.DateField(null=True, blank=True)
    audience = models.CharField(
        max_length=10, choices=Audience.choices, default=Audience.ALL
    )
    classroom = models.ForeignKey(
        "academics.ClassRoom",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="notices",
    )
    is_published = models.BooleanField(default=False)
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="notices",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-publish_date", "-created_at"]

    def __str__(self):
        return self.title

    def clean(self):
        if (
            self.publish_date
            and self.expiry_date
            and self.expiry_date < self.publish_date
        ):
            raise ValidationError(
                {"expiry_date": "Expiry date cannot be before the publish date."}
            )
        if self.audience == self.Audience.CLASS and not self.classroom_id:
            raise ValidationError(
                {"classroom": "Select a class for a class-specific notice."}
            )
        if self.audience != self.Audience.CLASS:
            self.classroom = None

    @property
    def is_active(self):
        if not self.is_published:
            return False
        today = timezone.localdate()
        if self.publish_date > today:
            return False
        return self.expiry_date is None or self.expiry_date >= today
