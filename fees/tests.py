from datetime import date
from decimal import Decimal

from django.test import TestCase
from django.urls import reverse

from academics.models import AcademicYear, ClassRoom, Enrollment, Section
from accounts.models import User
from students.models import StudentProfile

from .models import FeeStructure, FeeType, Payment, StudentFee


class FeeTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_user(
            username="admin", password="StrongPass123!", role=User.Role.ADMIN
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
        self.enrollment = Enrollment.objects.create(
            student=self.student,
            academic_year=self.year,
            classroom=self.classroom,
            section=self.section,
            roll_number=1,
        )
        self.fee_type = FeeType.objects.create(name="Tuition")
        self.structure = FeeStructure.objects.create(
            fee_type=self.fee_type,
            academic_year=self.year,
            classroom=self.classroom,
            amount=Decimal("100.00"),
            due_date=date(2026, 3, 1),
        )

    def test_admin_assigns_fee_to_enrolled_students(self):
        self.client.force_login(self.admin)
        response = self.client.post(
            reverse("fees:fee_assign"),
            {"fee_structure": self.structure.pk, "section": ""},
        )
        self.assertEqual(response.status_code, 302)
        student_fee = StudentFee.objects.get(
            enrollment=self.enrollment, fee_structure=self.structure
        )
        self.assertEqual(student_fee.amount_due, Decimal("100.00"))

    def test_payment_updates_balance_and_receipt_is_private(self):
        student_fee = StudentFee.objects.create(
            enrollment=self.enrollment,
            fee_structure=self.structure,
            amount_due=Decimal("100.00"),
            due_date=date(2030, 3, 1),
        )
        self.client.force_login(self.admin)
        response = self.client.post(
            reverse("fees:payment_create", args=[student_fee.pk]),
            {
                "amount": "40.00",
                "payment_date": "2026-02-01",
                "method": "CASH",
                "reference": "REF-1",
                "notes": "",
            },
        )
        self.assertEqual(response.status_code, 302)
        payment = Payment.objects.get(student_fee=student_fee)
        self.assertEqual(payment.amount, Decimal("40.00"))
        self.assertTrue(payment.receipt_number.startswith("RCPT-"))
        self.assertEqual(student_fee.balance, Decimal("60.00"))
        self.assertEqual(student_fee.status, "PARTIAL")

        receipt_url = reverse("fees:payment_receipt", args=[payment.pk])
        self.assertEqual(self.client.get(receipt_url).status_code, 200)

        self.client.force_login(self.student_user)
        self.assertEqual(self.client.get(receipt_url).status_code, 200)
        other_user = User.objects.create_user(
            username="other", password="StrongPass123!", role=User.Role.STUDENT
        )
        other = StudentProfile.objects.create(
            user=other_user, admission_number="ADM-2"
        )
        other_enrollment = Enrollment.objects.create(
            student=other,
            academic_year=self.year,
            classroom=self.classroom,
            section=self.section,
            roll_number=2,
        )
        other_fee = StudentFee.objects.create(
            enrollment=other_enrollment,
            fee_structure=self.structure,
            amount_due=Decimal("100.00"),
            due_date=date(2026, 3, 1),
        )
        other_payment = Payment.objects.create(
            student_fee=other_fee, amount=Decimal("10.00")
        )
        self.assertEqual(
            self.client.get(
                reverse("fees:payment_receipt", args=[other_payment.pk])
            ).status_code,
            403,
        )

    def test_payment_over_balance_is_rejected(self):
        student_fee = StudentFee.objects.create(
            enrollment=self.enrollment,
            fee_structure=self.structure,
            amount_due=Decimal("100.00"),
            due_date=date(2026, 3, 1),
        )
        self.client.force_login(self.admin)
        response = self.client.post(
            reverse("fees:payment_create", args=[student_fee.pk]),
            {
                "amount": "120.00",
                "payment_date": "2026-02-01",
                "method": "CASH",
                "reference": "",
                "notes": "",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Payment.objects.count(), 0)
        self.assertContains(response, "cannot exceed")

    def test_student_views_own_fees(self):
        StudentFee.objects.create(
            enrollment=self.enrollment,
            fee_structure=self.structure,
            amount_due=Decimal("100.00"),
            due_date=date(2026, 3, 1),
        )
        self.client.force_login(self.student_user)
        response = self.client.get(reverse("fees:my_fees"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Tuition")
