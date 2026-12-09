from django.urls import path

from . import views

app_name = "attendance"

urlpatterns = [
    path("", views.attendance_mark, name="attendance_mark"),
    path("register/", views.attendance_register, name="attendance_register"),
    path("export/", views.attendance_export, name="attendance_export"),
    path("student/<int:pk>/", views.attendance_student, name="attendance_student"),
]
