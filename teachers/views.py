from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db.models import Prefetch, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from accounts.decorators import admin_required, role_required
from accounts.models import User
from academics.models import TeachingAssignment

from .forms import TeacherForm, TeacherSelfForm
from .models import TeacherProfile


def _teacher_queryset():
    return TeacherProfile.objects.select_related("user").prefetch_related(
        Prefetch(
            "assignments",
            queryset=TeachingAssignment.objects.select_related(
                "subject", "classroom", "section", "academic_year"
            ),
        )
    )


@admin_required
def teacher_list(request):
    query = request.GET.get("q", "").strip()
    status = request.GET.get("status", "")
    sort = request.GET.get("sort", "name")

    teachers = _teacher_queryset()
    if query:
        teachers = teachers.filter(
            Q(user__first_name__icontains=query)
            | Q(user__last_name__icontains=query)
            | Q(user__username__icontains=query)
            | Q(user__email__icontains=query)
            | Q(employee_id__icontains=query)
            | Q(qualification__icontains=query)
        )
    if status == "active":
        teachers = teachers.filter(user__is_active=True)
    elif status == "inactive":
        teachers = teachers.filter(user__is_active=False)
    sort_fields = {
        "name": "user__first_name",
        "employee": "employee_id",
        "qualification": "qualification",
        "status": "user__is_active",
        "created": "created_at",
    }
    descending = sort.startswith("-")
    sort_field = sort_fields.get(sort.lstrip("-"), "user__first_name")
    ordering = f"-{sort_field}" if descending else sort_field
    teachers = teachers.order_by(ordering, "user__last_name")

    paginator = Paginator(teachers, 10)
    page_obj = paginator.get_page(request.GET.get("page"))
    return render(
        request,
        "teachers/teacher_list.html",
        {"page_obj": page_obj, "query": query, "status": status, "sort": sort},
    )


@login_required
def teacher_detail(request, pk):
    teacher = get_object_or_404(_teacher_queryset(), pk=pk)
    can_manage = request.user.is_superuser or request.user.role == "ADMIN"
    owns_profile = getattr(request.user, "teacher_profile", None) == teacher
    if not (can_manage or owns_profile):
        raise PermissionDenied
    return render(
        request,
        "teachers/teacher_detail.html",
        {"teacher": teacher, "can_manage": can_manage},
    )


@admin_required
def teacher_create(request):
    form = TeacherForm(request.POST or None, request.FILES or None)
    if request.method == "POST" and form.is_valid():
        teacher = form.save()
        messages.success(request, f"Teacher {teacher.full_name} was created.")
        return redirect("teachers:teacher_detail", pk=teacher.pk)
    return render(
        request,
        "teachers/teacher_form.html",
        {"form": form, "title": "Add teacher"},
    )


@admin_required
def teacher_update(request, pk):
    teacher = get_object_or_404(TeacherProfile.objects.select_related("user"), pk=pk)
    form = TeacherForm(
        request.POST or None, request.FILES or None, profile=teacher
    )
    if request.method == "POST" and form.is_valid():
        teacher = form.save()
        messages.success(request, f"Teacher {teacher.full_name} was updated.")
        return redirect("teachers:teacher_detail", pk=teacher.pk)
    return render(
        request,
        "teachers/teacher_form.html",
        {"form": form, "title": "Edit teacher", "teacher": teacher},
    )


@role_required(User.Role.TEACHER)
def teacher_self_update(request):
    profile = get_object_or_404(
        TeacherProfile.objects.select_related("user"), user=request.user
    )
    form = TeacherSelfForm(
        request.POST or None, request.FILES or None, profile=profile
    )
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Your profile was updated.")
        return redirect("teachers:teacher_detail", pk=profile.pk)
    return render(
        request,
        "teachers/teacher_self_form.html",
        {"form": form, "teacher": profile},
    )


@admin_required
@require_POST
def teacher_toggle_active(request, pk):
    teacher = get_object_or_404(TeacherProfile.objects.select_related("user"), pk=pk)
    teacher.user.is_active = not teacher.user.is_active
    teacher.user.save(update_fields=["is_active"])
    state = "activated" if teacher.user.is_active else "deactivated"
    messages.success(request, f"{teacher.full_name} was {state}.")
    return redirect("teachers:teacher_detail", pk=teacher.pk)
