from django.urls import path

from . import views

urlpatterns = [
    path("", views.space_list, name="space_list"),
    path("manage/", views.space_manage, name="space_manage"),
    path("manage/new/", views.space_create, name="space_create"),
    path("manage/<int:pk>/edit/", views.space_edit, name="space_edit"),
    path("manage/<int:pk>/delete/", views.space_delete, name="space_delete"),
    path("manage/<int:pk>/floor-closure/", views.floor_closure, name="floor_closure"),
]
