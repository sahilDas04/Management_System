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

from .models import Notice


class NoticeTests(TestCase):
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
        self.allowed_teacher_user = User.objects.create_user(
            username="publisher",
            password="StrongPass123!",
            role=User.Role.TEACHER,
            can_publish_notices=True,
        )
        self.allowed_teacher = TeacherProfile.objects.create(
            user=self.allowed_teacher_user, employee_id="EMP-2"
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
        TeachingAssignment.objects.create(
            teacher=self.teacher,
            subject=self.subject,
            classroom=self.classroom,
            section=self.section,
            academic_year=self.year,
        )

    def make_notice(self, title, audience=Notice.Audience.ALL, published=True, **kwargs):
        return Notice.objects.create(
            title=title,
            description="Details",
            publish_date=date(2026, 1, 1),
            expiry_date=date(2030, 1, 1),
            audience=audience,
            is_published=published,
            **kwargs,
        )

    def test_student_sees_relevant_active_notices_only(self):
        self.make_notice("Everyone")
        self.make_notice("Students only", audience=Notice.Audience.STUDENTS)
        self.make_notice(
            "Grade 1 notice",
            audience=Notice.Audience.CLASS,
            classroom=self.classroom,
        )
        self.make_notice("Draft", published=False)
        self.make_notice(
            "Other class",
            audience=Notice.Audience.CLASS,
            classroom=ClassRoom.objects.create(name="Grade 2"),
        )
        self.client.force_login(self.student_user)
        response = self.client.get(reverse("notices:notice_list"))
        self.assertContains(response, "Everyone")
        self.assertContains(response, "Students only")
        self.assertContains(response, "Grade 1 notice")
        self.assertNotContains(response, "Draft")
        self.assertNotContains(response, "Other class")

    def test_teacher_requires_permission_to_create_notice(self):
        self.client.force_login(self.teacher_user)
        response = self.client.post(
            reverse("notices:notice_create"),
            {
                "title": "Unauthorized",
                "description": "No",
                "publish_date": "2026-01-01",
                "audience": Notice.Audience.ALL,
                "is_published": "on",
            },
        )
        self.assertEqual(response.status_code, 403)

        self.client.force_login(self.allowed_teacher_user)
        response = self.client.post(
            reverse("notices:notice_create"),
            {
                "title": "Authorized notice",
                "description": "Yes",
                "publish_date": "2026-01-01",
                "audience": Notice.Audience.ALL,
                "is_published": "on",
            },
        )
        self.assertEqual(response.status_code, 302)
        notice = Notice.objects.get(title="Authorized notice")
        self.assertEqual(notice.author, self.allowed_teacher_user)

    def test_teacher_can_manage_own_draft_and_archive(self):
        notice = self.make_notice(
            "Teacher draft", published=False, author=self.allowed_teacher_user
        )
        self.client.force_login(self.allowed_teacher_user)
        response = self.client.get(reverse("notices:notice_detail", args=[notice.pk]))
        self.assertEqual(response.status_code, 200)
        response = self.client.post(reverse("notices:notice_toggle", args=[notice.pk]))
        self.assertEqual(response.status_code, 302)
        notice.refresh_from_db()
        self.assertTrue(notice.is_published)

    def test_student_cannot_view_draft_detail(self):
        notice = self.make_notice("Secret", published=False, author=self.admin)
        self.client.force_login(self.student_user)
        response = self.client.get(reverse("notices:notice_detail", args=[notice.pk]))
        self.assertEqual(response.status_code, 403)
