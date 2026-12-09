from datetime import date

from django.test import TestCase
from django.urls import reverse

from academics.models import (
    AcademicYear,
    ClassRoom,
    Enrollment,
    Section,
    Subject,
    TeachingAssignment,
)
from accounts.models import User
from students.models import StudentProfile
from teachers.models import TeacherProfile

from .models import Attendance, attendance_percentage


class AttendanceTests(TestCase):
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
            name="2026", start_date=date(2026, 1, 1), end_date=date(2026, 12, 31)
        )
        self.classroom = ClassRoom.objects.create(name="Grade 1")
        self.section = Section.objects.create(classroom=self.classroom, name="A")
        self.subject = Subject.objects.create(name="Math", code="MATH")
        self.enrollment = Enrollment.objects.create(
            student=self.student,
            academic_year=self.year,
            classroom=self.classroom,
            section=self.section,
            roll_number=1,
        )
        TeachingAssignment.objects.create(
            teacher=self.teacher,
            subject=self.subject,
            classroom=self.classroom,
            section=self.section,
            academic_year=self.year,
        )

    def test_admin_marks_attendance_and_updates_existing_record(self):
        self.client.force_login(self.admin)
        url = reverse("attendance:attendance_mark")
        payload = {
            "academic_year": self.year.pk,
            "classroom": self.classroom.pk,
            "section": self.section.pk,
            "date": "2026-02-01",
            f"e{self.enrollment.pk}-status": Attendance.Status.LATE,
            f"e{self.enrollment.pk}-remarks": "Bus delay",
        }
        response = self.client.post(url, payload)
        self.assertEqual(response.status_code, 302)
        record = Attendance.objects.get(
            enrollment=self.enrollment, date=date(2026, 2, 1)
        )
        self.assertEqual(record.status, Attendance.Status.LATE)

        payload[f"e{self.enrollment.pk}-status"] = Attendance.Status.PRESENT
        self.client.post(url, payload)
        self.assertEqual(
            Attendance.objects.filter(enrollment=self.enrollment).count(), 1
        )
        record.refresh_from_db()
        self.assertEqual(record.status, Attendance.Status.PRESENT)

    def test_teacher_cannot_mark_unassigned_section(self):
        other_section = Section.objects.create(classroom=self.classroom, name="B")
        self.client.force_login(self.teacher_user)
        response = self.client.get(
            reverse("attendance:attendance_mark"),
            {
                "academic_year": self.year.pk,
                "classroom": self.classroom.pk,
                "section": other_section.pk,
                "date": "2026-02-01",
            },
        )
        self.assertEqual(response.status_code, 403)

    def test_student_can_view_own_attendance_but_not_another(self):
        other_user = User.objects.create_user(
            username="other", password="StrongPass123!", role=User.Role.STUDENT
        )
        other = StudentProfile.objects.create(
            user=other_user, admission_number="ADM-2"
        )
        self.client.force_login(self.student_user)
        response = self.client.get(
            reverse("attendance:attendance_student", args=[self.student.pk])
        )
        self.assertEqual(response.status_code, 200)
        response = self.client.get(
            reverse("attendance:attendance_student", args=[other.pk])
        )
        self.assertEqual(response.status_code, 403)

    def test_attendance_percentage_rule(self):
        self.assertEqual(attendance_percentage(3, 1, 5), 80.0)
        self.assertEqual(attendance_percentage(0, 0, 0), 0.0)
