from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import models


class GradeScale(models.Model):
    name = models.CharField(max_length=50, unique=True)
    min_percentage = models.DecimalField(max_digits=5, decimal_places=2)
    max_percentage = models.DecimalField(max_digits=5, decimal_places=2)
    grade = models.CharField(max_length=5)
    grade_point = models.DecimalField(
        max_digits=3, decimal_places=2, null=True, blank=True
    )

    class Meta:
        ordering = ["-min_percentage"]

    def __str__(self):
        return f"{self.name}: {self.grade}"

    def clean(self):
        if (
            self.min_percentage is not None
            and self.max_percentage is not None
            and self.max_percentage < self.min_percentage
        ):
            raise ValidationError(
                {"max_percentage": "Maximum percentage cannot be below the minimum."}
            )


class Exam(models.Model):
    name = models.CharField(max_length=150)
    academic_year = models.ForeignKey(
        "academics.AcademicYear",
        on_delete=models.PROTECT,
        related_name="exams",
    )
    start_date = models.DateField()
    end_date = models.DateField()
    is_published = models.BooleanField(default=False)

    class Meta:
        ordering = ["-start_date", "name"]
        constraints = [
            models.UniqueConstraint(
                fields=["name", "academic_year"], name="unique_exam_per_year"
            )
        ]

    def __str__(self):
        return f"{self.name} ({self.academic_year})"

    def clean(self):
        if self.start_date and self.end_date and self.end_date < self.start_date:
            raise ValidationError({"end_date": "End date cannot be before the start date."})


class ExamSubject(models.Model):
    exam = models.ForeignKey(Exam, on_delete=models.CASCADE, related_name="exam_subjects")
    classroom = models.ForeignKey(
        "academics.ClassRoom",
        on_delete=models.PROTECT,
        related_name="exam_subjects",
    )
    section = models.ForeignKey(
        "academics.Section",
        on_delete=models.PROTECT,
        related_name="exam_subjects",
    )
    subject = models.ForeignKey(
        "academics.Subject",
        on_delete=models.PROTECT,
        related_name="exam_subjects",
    )
    max_marks = models.PositiveIntegerField(default=100)
    pass_marks = models.PositiveIntegerField(default=40)

    class Meta:
        ordering = ["classroom__name", "section__name", "subject__name"]
        constraints = [
            models.UniqueConstraint(
                fields=["exam", "classroom", "section", "subject"],
                name="unique_exam_subject",
            )
        ]

    def __str__(self):
        return f"{self.exam} - {self.classroom} {self.section} - {self.subject}"

    def clean(self):
        if self.section_id and self.classroom_id:
            if self.section.classroom_id != self.classroom_id:
                raise ValidationError(
                    {"section": "The section does not belong to the selected class."}
                )
        if self.pass_marks and self.max_marks and self.pass_marks > self.max_marks:
            raise ValidationError(
                {"pass_marks": "Pass marks cannot exceed the maximum marks."}
            )


class Mark(models.Model):
    exam_subject = models.ForeignKey(
        ExamSubject, on_delete=models.CASCADE, related_name="marks"
    )
    enrollment = models.ForeignKey(
        "academics.Enrollment",
        on_delete=models.PROTECT,
        related_name="marks",
    )
    marks_obtained = models.DecimalField(
        max_digits=6, decimal_places=2, null=True, blank=True
    )
    is_absent = models.BooleanField(default=False)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["exam_subject", "enrollment__roll_number"]
        constraints = [
            models.UniqueConstraint(
                fields=["exam_subject", "enrollment"],
                name="unique_mark_per_subject_enrollment",
            )
        ]

    def __str__(self):
        return f"{self.enrollment.student.full_name} - {self.exam_subject}"

    def clean(self):
        if self.enrollment_id and self.exam_subject_id:
            if (
                self.enrollment.classroom_id != self.exam_subject.classroom_id
                or self.enrollment.section_id != self.exam_subject.section_id
                or self.enrollment.academic_year_id
                != self.exam_subject.exam.academic_year_id
            ):
                raise ValidationError(
                    {"enrollment": "The enrollment does not match the exam subject."}
                )
        if (
            not self.is_absent
            and self.marks_obtained is not None
            and self.marks_obtained > self.exam_subject.max_marks
        ):
            raise ValidationError(
                {"marks_obtained": "Marks cannot exceed the subject maximum."}
            )
        if self.marks_obtained is not None and self.marks_obtained < 0:
            raise ValidationError({"marks_obtained": "Marks cannot be negative."})


DEFAULT_GRADE_TABLE = [
    (90, "A+", Decimal("4.00")),
    (80, "A", Decimal("3.70")),
    (70, "B+", Decimal("3.30")),
    (60, "B", Decimal("3.00")),
    (50, "C", Decimal("2.00")),
    (40, "D", Decimal("1.00")),
    (0, "F", Decimal("0.00")),
]


def grade_for_percentage(percentage):
    scale = (
        GradeScale.objects.filter(
            min_percentage__lte=percentage, max_percentage__gte=percentage
        )
        .order_by("-min_percentage")
        .first()
    )
    if scale:
        return {
            "grade": scale.grade,
            "grade_point": scale.grade_point,
            "label": scale.name,
        }
    for threshold, grade, point in DEFAULT_GRADE_TABLE:
        if percentage >= threshold:
            return {"grade": grade, "grade_point": point, "label": ""}
    return {"grade": "F", "grade_point": Decimal("0.00"), "label": ""}
