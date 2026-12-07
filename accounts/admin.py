# Source / AI Citation
# Description: Django admin actions to verify/unverify profiles and ban/unban user accounts
# AI Use: Updated with Google Antigravity (Gemini) on 2026-12-07.
#   Prompt: "Allow administrators to verify accounts and ban or unban users directly in Django admin."

from django.contrib import admin
from django.contrib.auth import get_user_model
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin

from .models import KarmaAward, Profile

User = get_user_model()


class ProfileInline(admin.StackedInline):
    model = Profile
    can_delete = False
    extra = 0
    fields = ["is_verified", "picture"]


@admin.register(Profile)
class ProfileAdmin(admin.ModelAdmin):
    list_display = ["user", "is_verified", "picture"]
    list_filter = ["is_verified"]
    list_editable = ["is_verified"]
    search_fields = ["user__username", "user__email"]
    actions = ["verify_accounts", "unverify_accounts"]

    @admin.action(description="Verify selected accounts")
    def verify_accounts(self, request, queryset):
        queryset.update(is_verified=True)

    @admin.action(description="Remove verification from selected accounts")
    def unverify_accounts(self, request, queryset):
        queryset.update(is_verified=False)


try:
    admin.site.unregister(User)
except admin.sites.NotRegistered:
    pass


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    inlines = [ProfileInline]
    actions = ["ban_users", "unban_users"]

    @admin.action(description="Ban selected users (deactivate accounts)")
    def ban_users(self, request, queryset):
        queryset.update(is_active=False)

    @admin.action(description="Unban selected users (reactivate accounts)")
    def unban_users(self, request, queryset):
        queryset.update(is_active=True)


@admin.register(KarmaAward)
class KarmaAwardAdmin(admin.ModelAdmin):
    list_display = ["user", "points", "reason", "library", "created_at"]
    list_filter = ["reason", "library"]
    search_fields = ["user__username", "user__email", "library__name"]
