from django.core.exceptions import ValidationError
from django.db import models, transaction

from students.models import StudentProfile
from teachers.models import TeacherProfile


class AcademicYear(models.Model):
    name = models.CharField(max_length=100, unique=True)
    start_date = models.DateField()
    end_date = models.DateField()
    is_current = models.BooleanField(default=False)

    class Meta:
        ordering = ["-start_date"]

    def __str__(self):
        return self.name

    def clean(self):
        if self.start_date and self.end_date and self.end_date < self.start_date:
            raise ValidationError({"end_date": "End date cannot be before the start date."})

    def save(self, *args, **kwargs):
        with transaction.atomic():
            if self.is_current:
                AcademicYear.objects.exclude(pk=self.pk).update(is_current=False)
            super().save(*args, **kwargs)


class Subject(models.Model):
    name = models.CharField(max_length=100)
    code = models.CharField(max_length=20, unique=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return f"{self.name} ({self.code})"


class ClassRoom(models.Model):
    name = models.CharField(max_length=100, unique=True)
    subjects = models.ManyToManyField(Subject, blank=True, related_name="classrooms")
    class_teacher = models.ForeignKey(
        TeacherProfile,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="homerooms",
    )

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class Section(models.Model):
    classroom = models.ForeignKey(
        ClassRoom, on_delete=models.CASCADE, related_name="sections"
    )
    name = models.CharField(max_length=50)

    class Meta:
        ordering = ["classroom__name", "name"]
        constraints = [
            models.UniqueConstraint(
                fields=["classroom", "name"], name="unique_section_per_classroom"
            )
        ]

    def __str__(self):
        return f"{self.classroom.name} - {self.name}"


class Enrollment(models.Model):
    student = models.ForeignKey(
        StudentProfile, on_delete=models.PROTECT, related_name="enrollments"
    )
    academic_year = models.ForeignKey(
        AcademicYear, on_delete=models.PROTECT, related_name="enrollments"
    )
    classroom = models.ForeignKey(
        ClassRoom, on_delete=models.PROTECT, related_name="enrollments"
    )
    section = models.ForeignKey(
        Section, on_delete=models.PROTECT, related_name="enrollments"
    )
    roll_number = models.PositiveIntegerField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["academic_year__start_date", "classroom__name", "roll_number"]
        constraints = [
            models.UniqueConstraint(
                fields=["student", "academic_year"],
                name="unique_student_academic_year",
            ),
            models.UniqueConstraint(
                fields=["academic_year", "classroom", "section", "roll_number"],
                name="unique_roll_per_class_section_year",
            ),
        ]

    def __str__(self):
        return f"{self.student.full_name} - {self.classroom} ({self.academic_year})"

    def clean(self):
        if self.section_id and self.classroom_id:
            if self.section.classroom_id != self.classroom_id:
                raise ValidationError({"section": "The section does not belong to the selected class."})


class TeachingAssignment(models.Model):
    teacher = models.ForeignKey(
        TeacherProfile, on_delete=models.PROTECT, related_name="assignments"
    )
    subject = models.ForeignKey(
        Subject, on_delete=models.PROTECT, related_name="assignments"
    )
    classroom = models.ForeignKey(
        ClassRoom, on_delete=models.PROTECT, related_name="assignments"
    )
    section = models.ForeignKey(
        Section, on_delete=models.PROTECT, related_name="assignments"
    )
    academic_year = models.ForeignKey(
        AcademicYear, on_delete=models.PROTECT, related_name="assignments"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["academic_year__start_date", "classroom__name", "subject__name"]
        constraints = [
            models.UniqueConstraint(
                fields=["academic_year", "classroom", "section", "subject", "teacher"],
                name="unique_teaching_assignment",
            )
        ]

    def __str__(self):
        return (
            f"{self.teacher.full_name} - {self.subject} - "
            f"{self.classroom} ({self.section})"
        )

    def clean(self):
        if self.section_id and self.classroom_id:
            if self.section.classroom_id != self.classroom_id:
                raise ValidationError({"section": "The section does not belong to the selected class."})

