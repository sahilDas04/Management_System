from django.test import TestCase
from django.urls import reverse

from accounts.models import User

from .models import StudentProfile


class StudentAccessTests(TestCase):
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

    def test_admin_can_view_student_list(self):
        self.client.force_login(self.admin)
        response = self.client.get(reverse("students:student_list"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "ADM-001")

    def test_student_cannot_view_student_list(self):
        self.client.force_login(self.student_user)
        response = self.client.get(reverse("students:student_list"))
        self.assertEqual(response.status_code, 403)

    def test_admin_can_export_students_csv(self):
        self.client.force_login(self.admin)
        response = self.client.get(reverse("students:student_export"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "text/csv")
        self.assertIn("attachment;", response["Content-Disposition"])
        self.assertIn(b"ADM-001", response.content)

    def test_student_cannot_export_students_csv(self):
        self.client.force_login(self.student_user)
        response = self.client.get(reverse("students:student_export"))
        self.assertEqual(response.status_code, 403)

    def test_student_can_view_own_profile(self):
        self.client.force_login(self.student_user)
        response = self.client.get(
            reverse("students:student_detail", args=[self.student.pk])
        )
        self.assertEqual(response.status_code, 200)

    def test_student_cannot_view_another_profile(self):
        other_user = User.objects.create_user(
            username="other", password="StrongPass123!", role=User.Role.STUDENT
        )
        other = StudentProfile.objects.create(
            user=other_user, admission_number="ADM-002"
        )
        self.client.force_login(self.student_user)
        response = self.client.get(
            reverse("students:student_detail", args=[other.pk])
        )
        self.assertEqual(response.status_code, 403)

    def test_admin_can_create_student(self):
        self.client.force_login(self.admin)
        response = self.client.post(
            reverse("students:student_create"),
            {
                "username": "newstudent",
                "first_name": "New",
                "last_name": "Student",
                "email": "new@example.com",
                "phone": "555-0100",
                "password1": "StrongPass123!",
                "password2": "StrongPass123!",
                "admission_number": "ADM-003",
                "admission_date": "2026-01-01",
                "is_active": "on",
            },
        )
        self.assertEqual(response.status_code, 302)
        self.assertTrue(
            StudentProfile.objects.filter(admission_number="ADM-003").exists()
        )
        created = StudentProfile.objects.get(admission_number="ADM-003")
        self.assertEqual(created.user.role, User.Role.STUDENT)
        self.assertTrue(created.user.check_password("StrongPass123!"))
