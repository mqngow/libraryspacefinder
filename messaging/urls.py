
from django.urls import path

from . import views

urlpatterns = [
    path("", views.inbox, name="inbox"),
    path("start/", views.conversation_start, name="conversation_start"),
    path("broadcast/", views.broadcast_start, name="broadcast_start"),
    path("<int:pk>/", views.conversation_detail, name="conversation_detail"),
    path("<int:pk>/send/", views.conversation_send, name="conversation_send"),
    path(
        "<int:pk>/add-member/",
        views.conversation_add_member,
        name="conversation_add_member",
    ),
    path(
        "<int:pk>/report/",
        views.conversation_report,
        name="conversation_report",
    ),
]
