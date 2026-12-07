
from django.contrib import admin

from .models import Conversation, ConversationReport, DirectMessage


@admin.register(Conversation)
class ConversationAdmin(admin.ModelAdmin):
    list_display = ("id", "title", "is_broadcast", "updated_at")
    list_filter = ("is_broadcast",)
    search_fields = ("title", "members__username", "members__email")


@admin.register(DirectMessage)
class DirectMessageAdmin(admin.ModelAdmin):
    list_display = ("id", "conversation", "sender", "created_at")
    search_fields = ("sender__username", "conversation__title")


@admin.register(ConversationReport)
class ConversationReportAdmin(admin.ModelAdmin):
    list_display = (
        "conversation",
        "reporter",
        "status",
        "created_at",
    )
    list_filter = (
        "status",
        "created_at",
    )
    search_fields = (
        "conversation__title",
        "reporter__username",
        "reporter__email",
        "reason",
    )
    list_editable = ("status",)
    readonly_fields = (
        "conversation",
        "reporter",
        "reason",
        "created_at",
    )
    ordering = ("-created_at",)
