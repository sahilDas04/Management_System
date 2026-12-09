from datetime import date

from django.db import IntegrityError, transaction
from django.test import TestCase
from django.urls import reverse

from accounts.models import User
from students.models import StudentProfile

from .forms import EnrollmentForm
from .models import AcademicYear, ClassRoom, Enrollment, Section


class AcademicsTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_user(
            username="admin", password="StrongPass123!", role=User.Role.ADMIN
        )
        self.student_user = User.objects.create_user(
            username="student", password="StrongPass123!", role=User.Role.STUDENT
        )
        self.student = StudentProfile.objects.create(
            user=self.student_user, admission_number="ADM-001"
        )
        self.year = AcademicYear.objects.create(
            name="2026-2027",
            start_date=date(2026, 1, 1),
            end_date=date(2026, 12, 31),
            is_current=True,
        )
        self.classroom = ClassRoom.objects.create(name="Grade 10")
        self.section = Section.objects.create(classroom=self.classroom, name="A")

    def test_section_must_belong_to_classroom(self):
        other_class = ClassRoom.objects.create(name="Grade 11")
        other_section = Section.objects.create(classroom=other_class, name="A")
        form = EnrollmentForm(
            data={
                "student": self.student.pk,
                "academic_year": self.year.pk,
                "classroom": self.classroom.pk,
                "section": other_section.pk,
                "roll_number": 1,
            }
        )
        self.assertFalse(form.is_valid())
        self.assertIn("section", form.errors)

    def test_duplicate_roll_number_is_rejected(self):
        Enrollment.objects.create(
            student=self.student,
            academic_year=self.year,
            classroom=self.classroom,
            section=self.section,
            roll_number=1,
        )
        other_user = User.objects.create_user(
            username="other", password="StrongPass123!", role=User.Role.STUDENT
        )
        other_student = StudentProfile.objects.create(
            user=other_user, admission_number="ADM-002"
        )
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Enrollment.objects.create(
                    student=other_student,
                    academic_year=self.year,
                    classroom=self.classroom,
                    section=self.section,
                    roll_number=1,
                )

    def test_only_one_current_academic_year(self):
        second = AcademicYear.objects.create(
            name="2027-2028",
            start_date=date(2027, 1, 1),
            end_date=date(2027, 12, 31),
            is_current=True,
        )
        self.year.refresh_from_db()
        self.assertFalse(self.year.is_current)
        self.assertTrue(second.is_current)

    def test_admin_can_view_enrollments(self):
        self.client.force_login(self.admin)
        response = self.client.get(reverse("academics:enrollment_list"))
        self.assertEqual(response.status_code, 200)

    def test_student_cannot_view_academics(self):
        self.client.force_login(self.student_user)
        response = self.client.get(reverse("academics:enrollment_list"))
        self.assertEqual(response.status_code, 403)
