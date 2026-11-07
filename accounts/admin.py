from django.contrib import admin

from .models import KarmaAward, Profile


@admin.register(Profile)
class ProfileAdmin(admin.ModelAdmin):
    list_display = ["user", "picture"]
    search_fields = ["user__username", "user__email"]


@admin.register(KarmaAward)
class KarmaAwardAdmin(admin.ModelAdmin):
    list_display = ["user", "points", "reason", "library", "created_at"]
    list_filter = ["reason", "library"]
    search_fields = ["user__username", "user__email", "library__name"]
