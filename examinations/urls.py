from django.urls import path

from . import views

app_name = "examinations"

urlpatterns = [
    path("", views.exam_list, name="exam_list"),
    path("add/", views.exam_create, name="exam_create"),
    path("<int:pk>/", views.exam_detail, name="exam_detail"),
    path("<int:pk>/edit/", views.exam_update, name="exam_update"),
    path("<int:pk>/delete/", views.exam_delete, name="exam_delete"),
    path(
        "<int:exam_pk>/subjects/add/",
        views.exam_subject_create,
        name="exam_subject_create",
    ),
    path(
        "subjects/<int:pk>/edit/",
        views.exam_subject_update,
        name="exam_subject_update",
    ),
    path(
        "subjects/<int:pk>/delete/",
        views.exam_subject_delete,
        name="exam_subject_delete",
    ),
    path("marks/", views.marks_entry, name="marks_entry"),
    path("results/", views.exam_results, name="exam_results"),
    path("results/export/", views.exam_results_export, name="exam_results_export"),
    path("results/mine/", views.student_results, name="student_results"),
    path(
        "<int:exam_pk>/students/<int:student_pk>/report-card/",
        views.report_card,
        name="report_card",
    ),
]
