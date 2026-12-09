from django.urls import path

from . import views

app_name = "academics"

urlpatterns = [
    path("years/", views.academic_year_list, name="academic_year_list"),
    path("years/add/", views.academic_year_create, name="academic_year_create"),
    path("years/<int:pk>/edit/", views.academic_year_update, name="academic_year_update"),
    path("years/<int:pk>/delete/", views.academic_year_delete, name="academic_year_delete"),
    path("subjects/", views.subject_list, name="subject_list"),
    path("subjects/add/", views.subject_create, name="subject_create"),
    path("subjects/<int:pk>/edit/", views.subject_update, name="subject_update"),
    path("subjects/<int:pk>/delete/", views.subject_delete, name="subject_delete"),
    path("classes/", views.classroom_list, name="classroom_list"),
    path("classes/add/", views.classroom_create, name="classroom_create"),
    path("classes/<int:pk>/", views.classroom_detail, name="classroom_detail"),
    path("classes/<int:pk>/edit/", views.classroom_update, name="classroom_update"),
    path("classes/<int:pk>/delete/", views.classroom_delete, name="classroom_delete"),
    path("sections/", views.section_list, name="section_list"),
    path("sections/add/", views.section_create, name="section_create"),
    path("sections/<int:pk>/edit/", views.section_update, name="section_update"),
    path("sections/<int:pk>/delete/", views.section_delete, name="section_delete"),
    path("enrollments/", views.enrollment_list, name="enrollment_list"),
    path("enrollments/add/", views.enrollment_create, name="enrollment_create"),
    path("enrollments/<int:pk>/edit/", views.enrollment_update, name="enrollment_update"),
    path("enrollments/<int:pk>/delete/", views.enrollment_delete, name="enrollment_delete"),
    path("assignments/", views.assignment_list, name="assignment_list"),
    path("assignments/add/", views.assignment_create, name="assignment_create"),
    path("assignments/<int:pk>/edit/", views.assignment_update, name="assignment_update"),
    path("assignments/<int:pk>/delete/", views.assignment_delete, name="assignment_delete"),
]
