from django.urls import path

from . import views

urlpatterns = [
    path("", views.group_list, name="study_group_list"),
    path("create/", views.group_create, name="study_group_create"),
    path("sessions/create/", views.session_create, name="study_session_create"),
    path("sessions/<int:pk>/rsvp/", views.session_rsvp, name="study_session_rsvp"),
    path("partners/save/", views.partner_listing_save, name="partner_listing_save"),
    path(
        "partners/<int:pk>/remove/",
        views.partner_listing_remove,
        name="partner_listing_remove",
    ),
    path(
        "invitations/send/",
        views.invitation_send,
        name="study_invitation_send",
    ),
    path(
        "invitations/<int:pk>/respond/",
        views.invitation_respond,
        name="study_invitation_respond",
    ),
    path("<int:pk>/", views.group_detail, name="study_group_detail"),
    path("<int:pk>/edit/", views.group_edit, name="study_group_edit"),
    path("<int:pk>/delete/", views.group_delete, name="study_group_delete"),
    path("<int:pk>/join/", views.group_join, name="study_group_join"),
    path("<int:pk>/leave/", views.group_leave, name="study_group_leave"),
    path(
        "<int:pk>/sessions/create/",
        views.group_session_create,
        name="group_session_create",
    ),
]
