from django.core.exceptions import ValidationError
from django.db import models


class TimetableEntry(models.Model):
    class Day(models.TextChoices):
        MONDAY = "MON", "Monday"
        TUESDAY = "TUE", "Tuesday"
        WEDNESDAY = "WED", "Wednesday"
        THURSDAY = "THU", "Thursday"
        FRIDAY = "FRI", "Friday"
        SATURDAY = "SAT", "Saturday"

    academic_year = models.ForeignKey(
        "academics.AcademicYear",
        on_delete=models.PROTECT,
        related_name="timetable_entries",
    )
    classroom = models.ForeignKey(
        "academics.ClassRoom",
        on_delete=models.PROTECT,
        related_name="timetable_entries",
    )
    section = models.ForeignKey(
        "academics.Section",
        on_delete=models.PROTECT,
        related_name="timetable_entries",
    )
    subject = models.ForeignKey(
        "academics.Subject",
        on_delete=models.PROTECT,
        related_name="timetable_entries",
    )
    teacher = models.ForeignKey(
        "teachers.TeacherProfile",
        on_delete=models.PROTECT,
        related_name="timetable_entries",
    )
    day = models.CharField(max_length=3, choices=Day.choices)
    start_time = models.TimeField()
    end_time = models.TimeField()

    class Meta:
        ordering = ["day", "start_time"]
        constraints = [
            models.UniqueConstraint(
                fields=[
                    "academic_year",
                    "classroom",
                    "section",
                    "day",
                    "start_time",
                    "subject",
                ],
                name="unique_timetable_slot",
            )
        ]

    def __str__(self):
        return (
            f"{self.get_day_display()} {self.start_time}-{self.end_time}: "
            f"{self.subject} ({self.classroom} {self.section})"
        )

    def clean(self):
        if self.section_id and self.classroom_id:
            if self.section.classroom_id != self.classroom_id:
                raise ValidationError(
                    {"section": "The section does not belong to the selected class."}
                )
        if self.start_time and self.end_time and self.start_time >= self.end_time:
            raise ValidationError(
                {"end_time": "End time must be after the start time."}
            )
        if not (self.day and self.start_time and self.end_time):
            return

        clashes = TimetableEntry.objects.filter(day=self.day).exclude(pk=self.pk)
        for entry in clashes:
            if not (
                self.start_time < entry.end_time and self.end_time > entry.start_time
            ):
                continue
            if (
                entry.academic_year_id == self.academic_year_id
                and entry.classroom_id == self.classroom_id
                and entry.section_id == self.section_id
            ):
                raise ValidationError(
                    "This class and section already have a timetable entry in that time slot."
                )
            if self.teacher_id and entry.teacher_id == self.teacher_id:
                raise ValidationError(
                    "This teacher is already scheduled in another class at that time."
                )
