from django.contrib import admin

from .models import StudyGroup


@admin.register(StudyGroup)
class StudyGroupAdmin(admin.ModelAdmin):
    list_display = ("name", "course_code", "course_name", "creator", "created_at")
    search_fields = ("name", "course_code", "course_name", "description")
    list_filter = ("course_code",)
