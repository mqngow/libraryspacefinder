from django.core.validators import MinValueValidator
from django.db import models


class Library(models.Model):
    name = models.CharField(max_length=200)
    location = models.CharField(max_length=200)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class Space(models.Model):
    class SpaceType(models.TextChoices):
        STUDY_ROOM = "study_room", "Study room"
        OPEN_SEATING = "open_seating", "Open seating"
        QUIET_AREA = "quiet_area", "Quiet area"
        COMPUTER_LAB = "computer_lab", "Computer lab"

    class ClosureReason(models.TextChoices):
        MAINTENANCE = "maintenance", "Maintenance"
        PRIVATE_EVENT = "private_event", "Private event"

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

    class Meta:
        ordering = ["library__name", "name"]

    def __str__(self):
        return self.name
