def navigation(request):
    user = request.user
    if not user.is_authenticated:
        return {
            "is_admin_user": False,
            "is_teacher_user": False,
            "is_student_user": False,
        }
    return {
        "is_admin_user": user.is_superuser or user.role == "ADMIN",
        "is_teacher_user": user.role == "TEACHER",
        "is_student_user": user.role == "STUDENT",
    }
