from datetime import timedelta

from django.contrib.auth.decorators import login_required
from django.db.models import Count, DecimalField, F, Q, Sum, Value
from django.db.models.functions import Coalesce
from django.shortcuts import render
from django.utils import timezone

from academics.models import AcademicYear, ClassRoom, Enrollment, Subject, TeachingAssignment
from attendance.models import Attendance, attendance_percentage
from examinations.models import Exam
from examinations.services import exam_result_rows
from fees.models import Payment, StudentFee
from notices.models import Notice
from students.models import StudentProfile
from teachers.models import TeacherProfile


@login_required
def home(request):
    user = request.user
    context = {"current_year": AcademicYear.objects.filter(is_current=True).first()}

    if user.is_superuser or user.role == "ADMIN":
        today = timezone.localdate()
        status_counts = {
            row["status"]: row["count"]
            for row in Attendance.objects.filter(date=today)
            .values("status")
            .annotate(count=Count("id"))
        }
        total_today = sum(status_counts.values())
        total_billed = (
            StudentFee.objects.aggregate(total=Sum("amount_due"))["total"] or 0
        )
        total_collected = (
            Payment.objects.aggregate(total=Sum("amount"))["total"] or 0
        )
        fee_balances = StudentFee.objects.annotate(
            paid_total=Coalesce(
                Sum("payments__amount"),
                Value(0),
                output_field=DecimalField(max_digits=12, decimal_places=2),
            )
        )
        overdue_count = fee_balances.filter(
            paid_total__lt=F("amount_due"), due_date__lt=today
        ).count()

        trend = []
        for offset in range(6, -1, -1):
            day = today - timedelta(days=offset)
            counts = {
                row["status"]: row["count"]
                for row in Attendance.objects.filter(date=day)
                .values("status")
                .annotate(count=Count("id"))
            }
            total = sum(counts.values())
            trend.append(
                {
                    "date": day,
                    "total": total,
                    "percentage": attendance_percentage(
                        counts.get(Attendance.Status.PRESENT, 0),
                        counts.get(Attendance.Status.LATE, 0),
                        total,
                    ),
                }
            )

        active_notices = Notice.objects.filter(
            is_published=True, publish_date__lte=today
        ).filter(Q(expiry_date__isnull=True) | Q(expiry_date__gte=today))

        recent_exams = list(
            Exam.objects.select_related("academic_year").order_by("-start_date")[:5]
        )
        exam_performance = None
        if recent_exams:
            latest_exam = recent_exams[0]
            rows = exam_result_rows(latest_exam)
            complete = [row for row in rows if row["is_complete"]]
            passed = [row for row in complete if row["passed"]]
            exam_performance = {
                "exam": latest_exam,
                "total": len(rows),
                "passed": len(passed),
                "failed": len(complete) - len(passed),
                "incomplete": len(rows) - len(complete),
                "pass_rate": round(len(passed) * 100 / len(complete), 1)
                if complete
                else 0,
            }

        context.update(
            {
                "student_count": StudentProfile.objects.filter(user__is_active=True).count(),
                "teacher_count": TeacherProfile.objects.filter(user__is_active=True).count(),
                "class_count": ClassRoom.objects.count(),
                "subject_count": Subject.objects.count(),
                "recent_students": StudentProfile.objects.select_related("user").order_by(
                    "-created_at"
                )[:5],
                "recent_enrollments": Enrollment.objects.select_related(
                    "student__user", "classroom", "section", "academic_year"
                ).order_by("-created_at")[:5],
                "today_attendance": {
                    "total": total_today,
                    "present": status_counts.get(Attendance.Status.PRESENT, 0),
                    "absent": status_counts.get(Attendance.Status.ABSENT, 0),
                    "late": status_counts.get(Attendance.Status.LATE, 0),
                    "leave": status_counts.get(Attendance.Status.LEAVE, 0),
                },
                "fee_summary": {
                    "billed": total_billed,
                    "collected": total_collected,
                    "outstanding": max(total_billed - total_collected, 0),
                    "overdue_count": overdue_count,
                    "collection_percentage": round(
                        float(total_collected) * 100 / float(total_billed), 1
                    )
                    if total_billed
                    else 0,
                },
                "attendance_trend": trend,
                "recent_notices": active_notices[:5],
                "recent_exams": recent_exams,
                "exam_performance": exam_performance,
            }
        )
        return render(request, "dashboard/admin_home.html", context)

    if user.role == "TEACHER":
        profile = getattr(user, "teacher_profile", None)
        assignments = (
            TeachingAssignment.objects.select_related(
                "subject", "classroom", "section", "academic_year"
            )
            .filter(teacher=profile)
            .order_by("academic_year", "classroom", "section", "subject")
            if profile
            else TeachingAssignment.objects.none()
        )
        context.update({"profile": profile, "assignments": assignments})
        return render(request, "dashboard/teacher_home.html", context)

    profile = getattr(user, "student_profile", None)
    enrollments = (
        Enrollment.objects.select_related("classroom", "section", "academic_year")
        .filter(student=profile)
        .order_by("-academic_year__start_date")
        if profile
        else Enrollment.objects.none()
    )
    context.update({"profile": profile, "enrollments": enrollments})
    return render(request, "dashboard/student_home.html", context)

