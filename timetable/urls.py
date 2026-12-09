from django.urls import path

from . import views

app_name = "timetable"

urlpatterns = [
    path("", views.timetable_list, name="timetable_list"),
    path("my-schedule/", views.my_schedule, name="my_schedule"),
    path("my-timetable/", views.my_timetable, name="my_timetable"),
    path("add/", views.entry_create, name="entry_create"),
    path("<int:pk>/edit/", views.entry_update, name="entry_update"),
    path("<int:pk>/delete/", views.entry_delete, name="entry_delete"),
]
