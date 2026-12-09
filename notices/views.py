from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from academics.models import Enrollment, TeachingAssignment
from accounts.decorators import admin_required, role_required
from accounts.models import User

from .forms import NoticeForm
from .models import Notice


def _is_admin(user):
    return user.is_superuser or user.role == User.Role.ADMIN


def _can_manage(user):
    return _is_admin(user) or (
        user.role == User.Role.TEACHER and user.can_publish_notices
    )


def _teacher_classroom_ids(user):
    profile = getattr(user, "teacher_profile", None)
    if not profile:
        return []
    assigned = TeachingAssignment.objects.filter(teacher=profile).values_list(
        "classroom_id", flat=True
    )
    homerooms = profile.homerooms.values_list("pk", flat=True)
    return set(assigned) | set(homerooms)


def _relevant_notices(user):
    today = timezone.localdate()
    notices = Notice.objects.select_related("classroom", "author").filter(
        is_published=True,
        publish_date__lte=today,
    ).filter(Q(expiry_date__isnull=True) | Q(expiry_date__gte=today))

    if user.role == User.Role.TEACHER:
        classroom_ids = _teacher_classroom_ids(user)
        return notices.filter(
            Q(audience__in=[Notice.Audience.ALL, Notice.Audience.TEACHERS])
            | Q(audience=Notice.Audience.CLASS, classroom_id__in=classroom_ids)
        ).distinct()

    profile = getattr(user, "student_profile", None)
    classroom_ids = (
        Enrollment.objects.filter(student=profile).values_list(
            "classroom_id", flat=True
        )
        if profile
        else []
    )
    return notices.filter(
        Q(audience__in=[Notice.Audience.ALL, Notice.Audience.STUDENTS])
        | Q(audience=Notice.Audience.CLASS, classroom_id__in=classroom_ids)
    ).distinct()


@role_required(User.Role.ADMIN, User.Role.TEACHER, User.Role.STUDENT)
def notice_list(request):
    if _is_admin(request.user):
        notices = Notice.objects.select_related("classroom", "author")
        status = request.GET.get("status", "")
        audience = request.GET.get("audience", "")
        if status == "published":
            notices = notices.filter(is_published=True)
        elif status == "draft":
            notices = notices.filter(is_published=False)
        if audience:
            notices = notices.filter(audience=audience)
    else:
        notices = _relevant_notices(request.user)
        if request.user.role == User.Role.TEACHER and _can_manage(request.user):
            notices = (
                notices | Notice.objects.filter(author=request.user)
            ).distinct()
        status = ""
        audience = ""
    page_obj = Paginator(notices, 10).get_page(request.GET.get("page"))
    return render(
        request,
        "notices/notice_list.html",
        {
            "page_obj": page_obj,
            "notices": page_obj,
            "status": status,
            "audience": audience,
            "audience_choices": Notice.Audience.choices,
            "can_manage": _can_manage(request.user),
            "is_admin": _is_admin(request.user),
        },
    )


@role_required(User.Role.ADMIN, User.Role.TEACHER, User.Role.STUDENT)
def notice_detail(request, pk):
    notice = get_object_or_404(
        Notice.objects.select_related("classroom", "author"), pk=pk
    )
    if not _is_admin(request.user):
        allowed = _relevant_notices(request.user).filter(pk=pk).exists()
        if request.user.role == User.Role.TEACHER and _can_manage(request.user):
            allowed = allowed or notice.author_id == request.user.pk
        if not allowed:
            raise PermissionDenied
    return render(
        request,
        "notices/notice_detail.html",
        {
            "notice": notice,
            "can_manage": _can_manage(request.user)
            and (_is_admin(request.user) or notice.author_id == request.user.pk),
            "is_admin": _is_admin(request.user),
        },
    )


@role_required(User.Role.ADMIN, User.Role.TEACHER)
def notice_create(request):
    if not _can_manage(request.user):
        raise PermissionDenied
    form = NoticeForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        notice = form.save(commit=False)
        notice.author = request.user
        notice.save()
        messages.success(request, "Notice created.")
        return redirect("notices:notice_list")
    return render(
        request,
        "notices/notice_form.html",
        {"form": form, "title": "Create notice"},
    )


@role_required(User.Role.ADMIN, User.Role.TEACHER)
def notice_update(request, pk):
    notice = get_object_or_404(Notice, pk=pk)
    if not _is_admin(request.user):
        if not _can_manage(request.user) or notice.author_id != request.user.pk:
            raise PermissionDenied
    form = NoticeForm(request.POST or None, instance=notice)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Notice updated.")
        return redirect("notices:notice_detail", pk=notice.pk)
    return render(
        request,
        "notices/notice_form.html",
        {"form": form, "title": "Edit notice", "notice": notice},
    )


@role_required(User.Role.ADMIN, User.Role.TEACHER)
def notice_delete(request, pk):
    notice = get_object_or_404(Notice, pk=pk)
    if not _is_admin(request.user):
        if not _can_manage(request.user) or notice.author_id != request.user.pk:
            raise PermissionDenied
    if request.method == "POST":
        notice.delete()
        messages.success(request, "Notice deleted.")
        return redirect("notices:notice_list")
    return render(
        request,
        "notices/confirm_delete.html",
        {"object": notice, "title": "Delete notice"},
    )


@role_required(User.Role.ADMIN, User.Role.TEACHER)
def notice_toggle(request, pk):
    if request.method != "POST":
        return redirect("notices:notice_detail", pk=pk)
    notice = get_object_or_404(Notice, pk=pk)
    if not _is_admin(request.user):
        if not _can_manage(request.user) or notice.author_id != request.user.pk:
            raise PermissionDenied
    notice.is_published = not notice.is_published
    notice.save(update_fields=["is_published", "updated_at"])
    messages.success(
        request,
        "Notice published." if notice.is_published else "Notice archived.",
    )
    return redirect("notices:notice_detail", pk=notice.pk)
