
# Source / AI Citation
# Description: Library floor definitions (including Clemons 1-4), Space amenities, and admin-verified badge helper
# AI Use: Updated with Google Antigravity (Gemini) on 2026-12-07.
#   Prompt: "Fix Clemons Library so all four floors appear for crowd reporting and update condition report author verification."

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

from accounts.models import is_verified_user


class Library(models.Model):
    # Libraries whose non-reservable floors aren't represented in seeded Space rows.
    LIBRARY_FLOORS = {
        "Clemons Library": ["1", "2", "3", "4"],
    }

    name = models.CharField(max_length=200)
    location = models.CharField(max_length=200)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name

    def floor_names(self):
        """Return distinct floor labels in sorted order, including non-reservable floors."""
        floors = set(
            self.spaces.order_by("floor").values_list("floor", flat=True).distinct()
        )
        floors.update(self.LIBRARY_FLOORS.get(self.name, []))
        return sorted(floors)


class Space(models.Model):
    class SpaceType(models.TextChoices):
        STUDY_ROOM = "study_room", "Study room"
        OPEN_SEATING = "open_seating", "Open seating"
        QUIET_AREA = "quiet_area", "Quiet area"
        COMPUTER_LAB = "computer_lab", "Computer lab"

    class ClosureReason(models.TextChoices):
        MAINTENANCE = "maintenance", "Maintenance"
        PRIVATE_EVENT = "private_event", "Private event"

    class AvailabilityStatus(models.TextChoices):
        AVAILABLE = "available", "Available today"
        OCCUPIED = "occupied", "No available bookings for today"
        UNKNOWN = "unknown", "Not checked yet"

    library = models.ForeignKey(
        Library,
        on_delete=models.CASCADE,
        related_name="spaces",
    )
    name = models.CharField("Space name", max_length=200)
    space_type = models.CharField("Type", max_length=32, choices=SpaceType.choices)
    floor = models.CharField(max_length=50)
    capacity = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    description = models.TextField(blank=True)
    is_closed = models.BooleanField("Closed", default=False)
    closure_reason = models.CharField(
        "Reason for closure",
        max_length=32,
        choices=ClosureReason.choices,
        blank=True,
    )
    libcal_eid = models.PositiveIntegerField(
        "LibCal space ID",
        null=True,
        blank=True,
    )
    libcal_lid = models.PositiveIntegerField(
        "LibCal location ID",
        null=True,
        blank=True,
    )
    reservation_url = models.URLField(
        "Reservation URL",
        blank=True,
    )
    availability_status = models.CharField(
        "Live availability",
        max_length=32,
        choices=AvailabilityStatus.choices,
        default=AvailabilityStatus.UNKNOWN,
    )
    earliest_available_time = models.CharField(
        "Earliest reservation time today",
        max_length=32,
        blank=True,
    )
    availability_updated_at = models.DateTimeField(
        "Availability last updated",
        null=True,
        blank=True,
    )
    has_outlets = models.BooleanField("Outlets", default=False)
    is_quiet = models.BooleanField("Quiet zone", default=False)
    has_natural_light = models.BooleanField("Natural light", default=False)
    has_whiteboard = models.BooleanField("Whiteboard", default=False)

    AMENITY_FIELDS = [
        "has_outlets",
        "is_quiet",
        "has_natural_light",
        "has_whiteboard",
    ]

    class Meta:
        ordering = ["library__name", "name"]

    def __str__(self):
        return self.name

    @property
    def availability_label(self):
        if self.availability_status == self.AvailabilityStatus.AVAILABLE:
            if self.earliest_available_time:
                return f"Available today (earliest: {self.earliest_available_time})"
            return "Available today"
        if self.availability_status == self.AvailabilityStatus.OCCUPIED:
            return "No available bookings for today"
        return "Not checked yet"

    @property
    def amenity_labels(self):
        """Labels of the amenities this space offers."""
        return [
            self._meta.get_field(field).verbose_name
            for field in self.AMENITY_FIELDS
            if getattr(self, field)
        ]


def display_name(user):
    """Name shown beside a condition report or reply."""
    name = user.get_full_name().strip()
    return name or user.email or user.username


class ConditionReport(models.Model):
    """A discussion thread about the condition of one study space."""

    class Category(models.TextChoices):
        CLEANLINESS = "cleanliness", "Cleanliness"
        BROKEN_OUTLET = "broken_outlet", "Broken outlet"
        MISSING_WHITEBOARD = "missing_whiteboard", "Missing whiteboard"
        OTHER = "other", "Other"

    class ModerationStatus(models.TextChoices):
        OPEN = "open", "Open"
        DISMISSED = "dismissed", "Dismissed"
        RESOLVED = "resolved", "Resolved"

    space = models.ForeignKey(
        Space,
        on_delete=models.CASCADE,
        related_name="condition_reports",
    )
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="condition_reports",
    )
    category = models.CharField(
        "Condition",
        max_length=32,
        choices=Category.choices,
    )
    body = models.TextField("Message")
    image = models.ImageField(
        "Photo",
        upload_to="condition_reports/",
        blank=True,
    )
    status = models.CharField(
        "Moderation status",
        max_length=16,
        choices=ModerationStatus.choices,
        default=ModerationStatus.OPEN,
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-pk"]

    def __str__(self):
        return f"{self.get_category_display()} on {self.space}"

    @property
    def author_label(self):
        return display_name(self.author)

    @property
    def author_verified(self):
        return is_verified_user(self.author)

    def can_delete(self, user):
        """Authors may delete their own threads; staff may delete any thread."""
        return user.is_authenticated and (
            user.is_staff or user.pk == self.author_id
        )

    def delete(self, *args, **kwargs):
        if self.image:
            self.image.delete(save=False)
        return super().delete(*args, **kwargs)


class ConditionReply(models.Model):
    """A reply under a condition-report thread."""

    report = models.ForeignKey(
        ConditionReport,
        on_delete=models.CASCADE,
        related_name="replies",
    )
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="condition_replies",
    )
    body = models.TextField("Reply")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at", "pk"]

    def __str__(self):
        return f"Reply to report {self.report_id}"

    @property
    def author_label(self):
        return display_name(self.author)

    @property
    def author_verified(self):
        return is_verified_user(self.author)


class CrowdRating(models.Model):
    """A 1–10 crowd rating submitted for a library."""

    library = models.ForeignKey(
        Library,
        on_delete=models.CASCADE,
        related_name="crowd_ratings",
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="crowd_ratings",
    )
    score = models.PositiveSmallIntegerField(
        "How crowded (1–10)",
        validators=[MinValueValidator(1), MaxValueValidator(10)],
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-pk"]

    def __str__(self):
        return f"{self.library}: {self.score}/10"


class FloorCrowdReport(models.Model):
    """A one-tap report of how crowded one floor of a library is right now."""

    class Level(models.TextChoices):
        EMPTY = "empty", "Empty"
        BUSY = "busy", "Busy"
        FULL = "full", "Full"

    library = models.ForeignKey(
        Library,
        on_delete=models.CASCADE,
        related_name="floor_reports",
    )
    floor = models.CharField(max_length=50)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="floor_reports",
    )
    level = models.CharField(
        max_length=16,
        choices=Level.choices,
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-pk"]

    def __str__(self):
        return (
            f"{self.library}, {self.floor}: "
            f"{self.get_level_display()}"
        )
