from django.urls import path

from . import views

urlpatterns = [
    path("", views.space_list, name="space_list"),
    path("refresh-availability/", views.refresh_availability, name="refresh_availability"),
    path("libraries/<int:pk>/", views.library_detail, name="library_detail"),
    path("libraries/<int:pk>/crowd/", views.rate_library_crowd, name="rate_library_crowd"),
    path(
        "libraries/<int:pk>/floor-crowd/",
        views.report_floor_crowd,
        name="report_floor_crowd",
    ),
    path("<int:pk>/", views.space_detail, name="space_detail"),
    path(
        "<int:pk>/conditions/",
        views.condition_report_create,
        name="condition_report_create",
    ),
    path(
        "<int:pk>/conditions/<int:report_pk>/reply/",
        views.condition_reply,
        name="condition_reply",
    ),
    path(
        "<int:pk>/conditions/<int:report_pk>/delete/",
        views.condition_report_delete,
        name="condition_report_delete",
    ),
    path("manage/", views.space_manage, name="space_manage"),
    path("manage/new/", views.space_create, name="space_create"),
    path("manage/<int:pk>/edit/", views.space_edit, name="space_edit"),
    path("manage/<int:pk>/delete/", views.space_delete, name="space_delete"),
    path("manage/<int:pk>/floor-closure/", views.floor_closure, name="floor_closure"),
]
