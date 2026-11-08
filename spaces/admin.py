
from django.contrib import admin

from .models import (
    ConditionReply,
    ConditionReport,
    CrowdRating,
    FloorCrowdReport,
    Library,
    Space,
)


class SpaceInline(admin.TabularInline):
    model = Space
    extra = 0


@admin.register(Library)
class LibraryAdmin(admin.ModelAdmin):
    list_display = ("name", "location")
    search_fields = ("name", "location")
    inlines = [SpaceInline]


@admin.register(Space)
class SpaceAdmin(admin.ModelAdmin):
    list_display = (
        "name",
        "library",
        "space_type",
        "floor",
        "capacity",
        "is_closed",
        "closure_reason",
    )
    list_filter = (
        "space_type",
        "library",
        "is_closed",
        "closure_reason",
        *Space.AMENITY_FIELDS,
    )
    search_fields = (
        "name",
        "library__name",
        "library__location",
    )


class ConditionReplyInline(admin.TabularInline):
    model = ConditionReply
    extra = 0


@admin.register(ConditionReport)
class ConditionReportAdmin(admin.ModelAdmin):
    list_display = (
        "space",
        "category",
        "author",
        "status",
        "created_at",
    )
    list_filter = (
        "status",
        "category",
        "space__library",
    )
    search_fields = (
        "body",
        "space__name",
        "author__username",
        "author__email",
    )
    list_editable = ("status",)
    inlines = [ConditionReplyInline]


@admin.register(CrowdRating)
class CrowdRatingAdmin(admin.ModelAdmin):
    list_display = (
        "library",
        "score",
        "user",
        "created_at",
    )
    list_filter = (
        "library",
        "score",
    )


@admin.register(FloorCrowdReport)
class FloorCrowdReportAdmin(admin.ModelAdmin):
    list_display = (
        "library",
        "floor",
        "level",
        "user",
        "created_at",
    )
    list_filter = (
        "library",
        "level",
    )
