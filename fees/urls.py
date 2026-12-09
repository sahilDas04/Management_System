from django.urls import path

from . import views

app_name = "fees"

urlpatterns = [
    path("", views.student_fee_list, name="student_fee_list"),
    path("types/", views.fee_type_list, name="fee_type_list"),
    path("types/add/", views.fee_type_create, name="fee_type_create"),
    path("types/<int:pk>/edit/", views.fee_type_update, name="fee_type_update"),
    path("types/<int:pk>/delete/", views.fee_type_delete, name="fee_type_delete"),
    path("structures/", views.fee_structure_list, name="fee_structure_list"),
    path("structures/add/", views.fee_structure_create, name="fee_structure_create"),
    path(
        "structures/<int:pk>/edit/",
        views.fee_structure_update,
        name="fee_structure_update",
    ),
    path(
        "structures/<int:pk>/delete/",
        views.fee_structure_delete,
        name="fee_structure_delete",
    ),
    path("assign/", views.fee_assign, name="fee_assign"),
    path("export/", views.fee_export, name="fee_export"),
    path("my/", views.my_fees, name="my_fees"),
    path("<int:pk>/", views.student_fee_detail, name="student_fee_detail"),
    path("<int:pk>/edit/", views.student_fee_update, name="student_fee_update"),
    path(
        "<int:fee_pk>/payments/add/",
        views.payment_create,
        name="payment_create",
    ),
    path(
        "payments/<int:pk>/receipt/",
        views.payment_receipt,
        name="payment_receipt",
    ),
]
