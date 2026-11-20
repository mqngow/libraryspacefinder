from django.contrib import admin

from .models import StudyGroup, StudySession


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
