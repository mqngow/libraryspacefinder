from django.contrib import admin

from .models import (
    StudyGroup,
    StudyInvitation,
    StudyPartnerListing,
    StudySession,
)


@admin.register(StudyGroup)
class StudyGroupAdmin(admin.ModelAdmin):
    list_display = ("name", "course_code", "course_name", "creator", "created_at")
    search_fields = ("name", "course_code", "course_name", "description")
    list_filter = ("course_code",)


@admin.register(StudySession)
class StudySessionAdmin(admin.ModelAdmin):
    list_display = ("title", "course_code", "session_type", "starts_at", "group", "host")
    list_filter = ("session_type", "course_code")
    search_fields = ("title", "course_code", "course_name", "description")


@admin.register(StudyPartnerListing)
class StudyPartnerListingAdmin(admin.ModelAdmin):
    list_display = ("user", "course_code", "course_name", "focus", "is_active")
    list_filter = ("is_active", "course_code")
    search_fields = ("user__username", "course_code", "course_name", "focus")


@admin.register(StudyInvitation)
class StudyInvitationAdmin(admin.ModelAdmin):
    list_display = ("sender", "recipient", "course_code", "status", "created_at")
    list_filter = ("status", "course_code")
    search_fields = ("sender__username", "recipient__username", "course_code")
