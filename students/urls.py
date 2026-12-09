from django.urls import path

from . import views

app_name = "students"

urlpatterns = [
    path("", views.student_list, name="student_list"),
    path("add/", views.student_create, name="student_create"),
    path("export/", views.student_export, name="student_export"),
    path("profile/edit/", views.student_self_update, name="student_self_update"),
    path("<int:pk>/", views.student_detail, name="student_detail"),
    path("<int:pk>/edit/", views.student_update, name="student_update"),
    path("<int:pk>/toggle-active/", views.student_toggle_active, name="student_toggle_active"),
]
