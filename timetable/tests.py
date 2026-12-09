from datetime import date, time

from django.test import TestCase
from django.urls import reverse

from academics.models import (
    AcademicYear,
    ClassRoom,
    Enrollment,
    Section,
    Subject,
)
from accounts.models import User
from students.models import StudentProfile
from teachers.models import TeacherProfile

from .models import TimetableEntry


class TimetableTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_user(
            username="admin", password="StrongPass123!", role=User.Role.ADMIN
        )
        self.teacher_user = User.objects.create_user(
            username="teacher", password="StrongPass123!", role=User.Role.TEACHER
        )
        self.teacher = TeacherProfile.objects.create(
            user=self.teacher_user, employee_id="EMP-1"
        )
        self.student_user = User.objects.create_user(
            username="student", password="StrongPass123!", role=User.Role.STUDENT
        )
        self.student = StudentProfile.objects.create(
            user=self.student_user, admission_number="ADM-1"
        )
        self.year = AcademicYear.objects.create(
            name="2026",
            start_date=date(2026, 1, 1),
            end_date=date(2026, 12, 31),
            is_current=True,
        )
        self.classroom = ClassRoom.objects.create(name="Grade 1")
        self.section = Section.objects.create(classroom=self.classroom, name="A")
        self.subject = Subject.objects.create(name="Math", code="MATH")
        Enrollment.objects.create(
            student=self.student,
            academic_year=self.year,
            classroom=self.classroom,
            section=self.section,
            roll_number=1,
        )
        self.entry = TimetableEntry.objects.create(
            academic_year=self.year,
            classroom=self.classroom,
            section=self.section,
            subject=self.subject,
            teacher=self.teacher,
            day=TimetableEntry.Day.MONDAY,
            start_time=time(9, 0),
            end_time=time(10, 0),
        )

    def test_admin_creates_timetable_entry(self):
        other_subject = Subject.objects.create(name="Science", code="SCI")
        self.client.force_login(self.admin)
        response = self.client.post(
            reverse("timetable:entry_create"),
            {
                "academic_year": self.year.pk,
                "classroom": self.classroom.pk,
                "section": self.section.pk,
                "subject": other_subject.pk,
                "teacher": self.teacher.pk,
                "day": TimetableEntry.Day.TUESDAY,
                "start_time": "11:00",
                "end_time": "12:00",
            },
        )
        self.assertEqual(response.status_code, 302)
        self.assertTrue(
            TimetableEntry.objects.filter(
                day=TimetableEntry.Day.TUESDAY,
                subject=other_subject,
            ).exists()
        )

    def test_overlapping_class_slot_is_rejected(self):
        self.client.force_login(self.admin)
        response = self.client.post(
            reverse("timetable:entry_create"),
            {
                "academic_year": self.year.pk,
                "classroom": self.classroom.pk,
                "section": self.section.pk,
                "subject": self.subject.pk,
                "teacher": self.teacher.pk,
                "day": TimetableEntry.Day.MONDAY,
                "start_time": "09:30",
                "end_time": "10:30",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "already have a timetable entry")
        self.assertEqual(TimetableEntry.objects.count(), 1)

    def test_teacher_and_student_see_their_own_timetable(self):
        self.client.force_login(self.teacher_user)
        response = self.client.get(reverse("timetable:my_schedule"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Math")

        self.client.force_login(self.student_user)
        response = self.client.get(reverse("timetable:my_timetable"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Math")
