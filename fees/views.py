import csv
from decimal import Decimal

from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Count, DecimalField, F, Q, Sum, Value
from django.db.models.functions import Coalesce
from django.db.models.deletion import ProtectedError
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from academics.models import Enrollment, Section
from accounts.decorators import admin_required, role_required
from accounts.models import User

from .forms import (
    FeeAssignForm,
    FeeStructureForm,
    FeeTypeForm,
    PaymentForm,
    StudentFeeUpdateForm,
)
from .models import FeeStructure, FeeType, Payment, StudentFee


def _is_admin(user):
    return user.is_superuser or user.role == User.Role.ADMIN


def _fee_queryset():
    return StudentFee.objects.select_related(
        "enrollment__student__user",
        "enrollment__academic_year",
        "enrollment__classroom",
        "enrollment__section",
        "fee_structure__fee_type",
    ).annotate(
        paid_total=Coalesce(
            Sum("payments__amount"),
            Value(Decimal("0.00")),
            output_field=DecimalField(max_digits=12, decimal_places=2),
        )
    ).order_by("due_date", "enrollment__student__user__first_name")


def _filter_fees(request, queryset):
    search = request.GET.get("q", "").strip()
    year_id = request.GET.get("academic_year", "")
    classroom_id = request.GET.get("classroom", "")
    section_id = request.GET.get("section", "")
    status = request.GET.get("status", "")

    if search:
        queryset = queryset.filter(
            Q(enrollment__student__user__first_name__icontains=search)
            | Q(enrollment__student__user__last_name__icontains=search)
            | Q(enrollment__student__admission_number__icontains=search)
            | Q(enrollment__student__user__email__icontains=search)
        )
    if year_id:
        queryset = queryset.filter(enrollment__academic_year_id=year_id)
    if classroom_id:
        queryset = queryset.filter(enrollment__classroom_id=classroom_id)
    if section_id:
        queryset = queryset.filter(enrollment__section_id=section_id)

    today = timezone.localdate()
    if status == "PAID":
        queryset = queryset.filter(paid_total__gte=F("amount_due"))
    elif status == "PENDING":
        queryset = queryset.filter(
            paid_total=0, due_date__gte=today, amount_due__gt=0
        )
    elif status == "PARTIAL":
        queryset = queryset.filter(
            paid_total__gt=0, paid_total__lt=F("amount_due")
        )
    elif status == "OVERDUE":
        queryset = queryset.filter(
            paid_total__lt=F("amount_due"), due_date__lt=today
        )
    return queryset


def _sort_fees(request, queryset):
    sort_fields = {
        "due": "due_date",
        "student": "enrollment__student__user__first_name",
        "amount": "amount_due",
        "created": "created_at",
    }
    sort = request.GET.get("sort", "due")
    descending = sort.startswith("-")
    sort_field = sort_fields.get(sort.lstrip("-"), "due_date")
    ordering = f"-{sort_field}" if descending else sort_field
    return queryset.order_by(ordering, "enrollment__student__user__last_name")


def _filters(request):
    from academics.models import AcademicYear, ClassRoom

    return {
        "search": request.GET.get("q", ""),
        "year_id": request.GET.get("academic_year", ""),
        "classroom_id": request.GET.get("classroom", ""),
        "section_id": request.GET.get("section", ""),
        "status": request.GET.get("status", ""),
        "sort": request.GET.get("sort", "due"),
        "years": AcademicYear.objects.order_by("-start_date"),
        "classrooms": ClassRoom.objects.order_by("name"),
        "sections": Section.objects.select_related("classroom").order_by(
            "classroom__name", "name"
        ),
    }


def _totals(queryset):
    total_due = (
        queryset.aggregate(total=Sum("amount_due"))["total"] or Decimal("0.00")
    )
    total_paid = (
        Payment.objects.filter(student_fee__in=queryset).aggregate(
            total=Sum("amount")
        )["total"]
        or Decimal("0.00")
    )
    return {
        "total_due": total_due,
        "total_paid": total_paid,
        "total_balance": total_due - total_paid,
    }


def _can_view_fee(user, student_fee):
    if _is_admin(user):
        return True
    profile = getattr(user, "student_profile", None)
    return bool(profile and student_fee.enrollment.student_id == profile.pk)


@admin_required
def fee_type_list(request):
    return render(
        request,
        "fees/fee_type_list.html",
        {"fee_types": FeeType.objects.all()},
    )


@admin_required
def fee_type_create(request):
    form = FeeTypeForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Fee type created.")
        return redirect("fees:fee_type_list")
    return render(
        request,
        "fees/fee_type_form.html",
        {"form": form, "title": "Create fee type"},
    )


@admin_required
def fee_type_update(request, pk):
    fee_type = get_object_or_404(FeeType, pk=pk)
    form = FeeTypeForm(request.POST or None, instance=fee_type)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Fee type updated.")
        return redirect("fees:fee_type_list")
    return render(
        request,
        "fees/fee_type_form.html",
        {"form": form, "title": "Edit fee type", "object": fee_type},
    )


@admin_required
def fee_type_delete(request, pk):
    fee_type = get_object_or_404(FeeType, pk=pk)
    if request.method == "POST":
        try:
            fee_type.delete()
            messages.success(request, "Fee type deleted.")
        except ProtectedError:
            messages.error(
                request, "This fee type is used by fee structures and cannot be deleted."
            )
        return redirect("fees:fee_type_list")
    return render(
        request,
        "fees/confirm_delete.html",
        {"object": fee_type, "title": "Delete fee type"},
    )


@admin_required
def fee_structure_list(request):
    structures = FeeStructure.objects.select_related(
        "fee_type", "academic_year", "classroom"
    ).annotate(assigned_count=Count("student_fees"))
    return render(
        request,
        "fees/fee_structure_list.html",
        {"structures": structures},
    )


@admin_required
def fee_structure_create(request):
    form = FeeStructureForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Fee structure created.")
        return redirect("fees:fee_structure_list")
    return render(
        request,
        "fees/fee_structure_form.html",
        {"form": form, "title": "Create fee structure"},
    )


@admin_required
def fee_structure_update(request, pk):
    structure = get_object_or_404(FeeStructure, pk=pk)
    form = FeeStructureForm(request.POST or None, instance=structure)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Fee structure updated.")
        return redirect("fees:fee_structure_list")
    return render(
        request,
        "fees/fee_structure_form.html",
        {"form": form, "title": "Edit fee structure", "object": structure},
    )


@admin_required
def fee_structure_delete(request, pk):
    structure = get_object_or_404(FeeStructure, pk=pk)
    if request.method == "POST":
        try:
            structure.delete()
            messages.success(request, "Fee structure deleted.")
        except ProtectedError:
            messages.error(
                request,
                "This fee structure has assigned student fees and cannot be deleted.",
            )
        return redirect("fees:fee_structure_list")
    return render(
        request,
        "fees/confirm_delete.html",
        {"object": structure, "title": "Delete fee structure"},
    )


@admin_required
def fee_assign(request):
    form = FeeAssignForm(request.POST or None)
    created_count = 0
    if request.method == "POST" and form.is_valid():
        structure = form.cleaned_data["fee_structure"]
        section = form.cleaned_data["section"]
        enrollments = Enrollment.objects.filter(
            academic_year=structure.academic_year,
            classroom=structure.classroom,
        )
        if section:
            enrollments = enrollments.filter(section=section)
        existing = set(
            StudentFee.objects.filter(
                fee_structure=structure, enrollment__in=enrollments
            ).values_list("enrollment_id", flat=True)
        )
        pending = [
            StudentFee(
                enrollment=enrollment,
                fee_structure=structure,
                amount_due=structure.amount,
                due_date=structure.due_date,
            )
            for enrollment in enrollments
            if enrollment.pk not in existing
        ]
        if pending:
            StudentFee.objects.bulk_create(pending)
        created_count = len(pending)
        messages.success(
            request,
            f"Assigned this fee to {created_count} student(s).",
        )
        return redirect("fees:student_fee_list")
    return render(
        request,
        "fees/fee_assign.html",
        {"form": form, "created_count": created_count},
    )


@admin_required
def student_fee_list(request):
    fees = _sort_fees(request, _filter_fees(request, _fee_queryset()))
    totals = _totals(fees)
    page_obj = Paginator(fees, 25).get_page(request.GET.get("page"))
    return render(
        request,
        "fees/student_fee_list.html",
        {"page_obj": page_obj, "totals": totals, **_filters(request)},
    )


@role_required(User.Role.ADMIN, User.Role.STUDENT)
def student_fee_detail(request, pk):
    student_fee = get_object_or_404(_fee_queryset(), pk=pk)
    if not _can_view_fee(request.user, student_fee):
        raise PermissionDenied
    payments = student_fee.payments.select_related("received_by").all()
    return render(
        request,
        "fees/student_fee_detail.html",
        {
            "student_fee": student_fee,
            "payments": payments,
            "is_admin": _is_admin(request.user),
        },
    )


@admin_required
def student_fee_update(request, pk):
    student_fee = get_object_or_404(StudentFee, pk=pk)
    form = StudentFeeUpdateForm(request.POST or None, instance=student_fee)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Student fee updated.")
        return redirect("fees:student_fee_detail", pk=student_fee.pk)
    return render(
        request,
        "fees/student_fee_form.html",
        {"form": form, "student_fee": student_fee, "title": "Edit student fee"},
    )


@admin_required
def payment_create(request, fee_pk):
    student_fee = get_object_or_404(_fee_queryset(), pk=fee_pk)
    if student_fee.balance <= 0:
        messages.info(request, "This fee is already fully paid.")
        return redirect("fees:student_fee_detail", pk=student_fee.pk)
    form = PaymentForm(request.POST or None, student_fee=student_fee)
    if request.method == "POST" and form.is_valid():
        payment = form.save(commit=False)
        payment.student_fee = student_fee
        payment.received_by = request.user
        payment.save()
        messages.success(
            request, f"Payment recorded. Receipt number: {payment.receipt_number}."
        )
        return redirect("fees:payment_receipt", pk=payment.pk)
    return render(
        request,
        "fees/payment_form.html",
        {"form": form, "student_fee": student_fee},
    )


@role_required(User.Role.ADMIN, User.Role.STUDENT)
def payment_receipt(request, pk):
    payment = get_object_or_404(
        Payment.objects.select_related(
            "student_fee__enrollment__student__user",
            "student_fee__enrollment__classroom",
            "student_fee__enrollment__section",
            "student_fee__enrollment__academic_year",
            "student_fee__fee_structure__fee_type",
        ),
        pk=pk,
    )
    if not _can_view_fee(request.user, payment.student_fee):
        raise PermissionDenied
    return render(request, "fees/payment_receipt.html", {"payment": payment})


@admin_required
def fee_export(request):
    fees = _sort_fees(request, _filter_fees(request, _fee_queryset()))
    response = HttpResponse(content_type="text/csv")
    response["Content-Disposition"] = 'attachment; filename="fee-report.csv"'
    writer = csv.writer(response)
    writer.writerow(
        [
            "Admission number",
            "Student",
            "Academic year",
            "Class",
            "Section",
            "Fee type",
            "Amount due",
            "Paid",
            "Balance",
            "Due date",
            "Status",
        ]
    )
    for fee in fees:
        writer.writerow(
            [
                fee.enrollment.student.admission_number,
                fee.enrollment.student.full_name,
                fee.academic_year.name,
                fee.classroom.name,
                fee.enrollment.section.name,
                fee.fee_structure.fee_type.name,
                fee.amount_due,
                fee.paid_amount,
                fee.balance,
                fee.due_date,
                fee.get_status_display() if hasattr(fee, "get_status_display") else fee.status.title(),
            ]
        )
    return response


@role_required(User.Role.STUDENT)
def my_fees(request):
    profile = getattr(request.user, "student_profile", None)
    if not profile:
        fees = StudentFee.objects.none()
    else:
        fees = _fee_queryset().filter(enrollment__student=profile)
    totals = _totals(fees)
    return render(
        request,
        "fees/my_fees.html",
        {"fees": fees, "totals": totals},
    )
