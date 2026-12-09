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

from .models import Exam, ExamSubject, Mark
from .services import exam_result_rows


class ExaminationTests(TestCase):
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
        self.exam = Exam.objects.create(
            name="Midterm",
            academic_year=self.year,
            start_date=date(2026, 6, 1),
            end_date=date(2026, 6, 5),
            is_published=True,
        )
        self.exam_subject = ExamSubject.objects.create(
            exam=self.exam,
            classroom=self.classroom,
            section=self.section,
            subject=self.subject,
            max_marks=100,
            pass_marks=40,
        )

    def test_teacher_can_enter_marks_without_duplicates(self):
        self.client.force_login(self.teacher_user)
        url = reverse("examinations:marks_entry")
        payload = {
            "exam": self.exam.pk,
            "classroom": self.classroom.pk,
            "section": self.section.pk,
            "subject": self.subject.pk,
            f"m{self.enrollment.pk}-marks": "80",
        }
        response = self.client.post(url, payload)
        self.assertEqual(response.status_code, 302)
        self.assertEqual(
            Mark.objects.filter(
                exam_subject=self.exam_subject, enrollment=self.enrollment
            ).count(),
            1,
        )
        self.client.post(url, payload)
        mark = Mark.objects.get(
            exam_subject=self.exam_subject, enrollment=self.enrollment
        )
        self.assertEqual(mark.marks_obtained, 80)
        self.assertEqual(
            Mark.objects.filter(
                exam_subject=self.exam_subject, enrollment=self.enrollment
            ).count(),
            1,
        )

    def test_result_calculation_and_missing_marks(self):
        Mark.objects.create(
            exam_subject=self.exam_subject,
            enrollment=self.enrollment,
            marks_obtained=80,
        )
        rows = exam_result_rows(self.exam, self.classroom, self.section)
        self.assertEqual(rows[0]["total"], 80)
        self.assertEqual(rows[0]["percentage"], 80.0)
        self.assertEqual(rows[0]["outcome"], "Pass")
        self.assertEqual(rows[0]["grade"]["grade"], "A")

        Mark.objects.filter(enrollment=self.enrollment).delete()
        rows = exam_result_rows(self.exam, self.classroom, self.section)
        self.assertEqual(rows[0]["outcome"], "Incomplete")

    def test_admin_results_view_and_export(self):
        Mark.objects.create(
            exam_subject=self.exam_subject,
            enrollment=self.enrollment,
            marks_obtained=35,
        )
        self.client.force_login(self.admin)
        response = self.client.get(
            reverse("examinations:exam_results"),
            {
                "exam": self.exam.pk,
                "classroom": self.classroom.pk,
                "section": self.section.pk,
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Fail")
        response = self.client.get(
            reverse("examinations:exam_results_export"),
            {
                "exam": self.exam.pk,
                "classroom": self.classroom.pk,
                "section": self.section.pk,
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "text/csv")

    def test_student_can_only_view_own_report_card(self):
        Mark.objects.create(
            exam_subject=self.exam_subject,
            enrollment=self.enrollment,
            marks_obtained=90,
        )
        other_user = User.objects.create_user(
            username="other", password="StrongPass123!", role=User.Role.STUDENT
        )
        other = StudentProfile.objects.create(
            user=other_user, admission_number="ADM-2"
        )
        self.client.force_login(self.student_user)
        response = self.client.get(
            reverse(
                "examinations:report_card",
                args=[self.exam.pk, self.student.pk],
            )
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "A+")
        response = self.client.get(
            reverse("examinations:report_card", args=[self.exam.pk, other.pk])
        )
        self.assertEqual(response.status_code, 403)

    def test_teacher_cannot_enter_marks_for_unassigned_section(self):
        other_section = Section.objects.create(classroom=self.classroom, name="B")
        other_student_user = User.objects.create_user(
            username="other2", password="StrongPass123!", role=User.Role.STUDENT
        )
        other_student = StudentProfile.objects.create(
            user=other_student_user, admission_number="ADM-3"
        )
        Enrollment.objects.create(
            student=other_student,
            academic_year=self.year,
            classroom=self.classroom,
            section=other_section,
            roll_number=1,
        )
        other_exam_subject = ExamSubject.objects.create(
            exam=self.exam,
            classroom=self.classroom,
            section=other_section,
            subject=self.subject,
        )
        self.client.force_login(self.teacher_user)
        response = self.client.get(
            reverse("examinations:marks_entry"),
            {
                "exam": self.exam.pk,
                "classroom": self.classroom.pk,
                "section": other_section.pk,
                "subject": self.subject.pk,
            },
        )
        self.assertEqual(response.status_code, 403)
