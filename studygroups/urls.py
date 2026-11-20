from django.urls import path

from . import views

urlpatterns = [
    path("", views.group_list, name="study_group_list"),
    path("create/", views.group_create, name="study_group_create"),
    path("<int:pk>/", views.group_detail, name="study_group_detail"),
    path("<int:pk>/join/", views.group_join, name="study_group_join"),
    path("<int:pk>/leave/", views.group_leave, name="study_group_leave"),
]
