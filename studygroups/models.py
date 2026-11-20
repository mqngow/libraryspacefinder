import re

from django.conf import settings
from django.db import models

from messaging.models import Conversation


def normalize_course_code(raw):
    """Normalize course codes like 'cs3240' or ' econ  2010 ' to 'CS 3240' / 'ECON 2010'."""
    cleaned = " ".join((raw or "").strip().upper().split())
    return re.sub(r"^([A-Z]+)\s*(\d+[A-Z0-9]*)$", r"\1 \2", cleaned)


class StudyGroup(models.Model):
    """A student study group organized around a course code."""

    name = models.CharField("Group name", max_length=200)
    course_code = models.CharField("Course code", max_length=32)
    course_name = models.CharField("Course name", max_length=200, blank=True)
    description = models.TextField(max_length=2000, blank=True)
    creator = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="created_study_groups",
    )
    members = models.ManyToManyField(
        settings.AUTH_USER_MODEL,
        related_name="study_groups",
        blank=True,
    )
    conversation = models.OneToOneField(
        "messaging.Conversation",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="study_group",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-pk"]

    def __str__(self):
        return f"{self.course_code}: {self.name}"

    def save(self, *args, **kwargs):
        self.course_code = normalize_course_code(self.course_code)
        super().save(*args, **kwargs)

    def is_member(self, user):
        return user.is_authenticated and self.members.filter(pk=user.pk).exists()

    def ensure_conversation(self):
        """Create a linked private group conversation if one does not yet exist."""
        if self.conversation_id is None:
            conversation = Conversation.objects.create(
                title=f"{self.course_code}: {self.name}"[:200]
            )
            self.conversation = conversation
            self.save(update_fields=["conversation"])
        member_ids = list(self.members.values_list("pk", flat=True))
        if member_ids:
            self.conversation.members.add(*member_ids)
        return self.conversation

    def add_member(self, user):
        self.members.add(user)
        if self.conversation_id:
            self.conversation.members.add(user)

    def remove_member(self, user):
        self.members.remove(user)
        if self.conversation_id:
            self.conversation.members.remove(user)


class StudySession(models.Model):
    """A scheduled review session, project work group, or study meetup."""

    class SessionType(models.TextChoices):
        REVIEW = "review", "Review session"
        PROJECT = "project", "Project work group"
        EXAM_PREP = "exam_prep", "Exam prep"
        PROBLEM_SET = "problem_set", "Problem sets"
        GENERAL = "general", "General study"

    group = models.ForeignKey(
        StudyGroup,
        on_delete=models.CASCADE,
        related_name="sessions",
        null=True,
        blank=True,
    )
    title = models.CharField("Session title", max_length=200)
    course_code = models.CharField("Course code", max_length=32)
    course_name = models.CharField("Course name", max_length=200, blank=True)
    session_type = models.CharField(
        "Session type",
        max_length=32,
        choices=SessionType.choices,
        default=SessionType.REVIEW,
    )
    starts_at = models.DateTimeField("Starts at")
    ends_at = models.DateTimeField("Ends at", null=True, blank=True)
    space = models.ForeignKey(
        "spaces.Space",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="study_sessions",
    )
    location_note = models.CharField(
        "Location note (optional)", max_length=200, blank=True
    )
    description = models.TextField(max_length=2000, blank=True)
    host = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="hosted_study_sessions",
    )
    attendees = models.ManyToManyField(
        settings.AUTH_USER_MODEL,
        related_name="rsvped_study_sessions",
        blank=True,
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["starts_at", "pk"]

    def __str__(self):
        return f"{self.course_code}: {self.title}"

    def save(self, *args, **kwargs):
        if not self.course_code and self.group_id:
            self.course_code = self.group.course_code
        if not self.course_name and self.group_id:
            self.course_name = self.group.course_name
        self.course_code = normalize_course_code(self.course_code)
        super().save(*args, **kwargs)

    def has_rsvp(self, user):
        return user.is_authenticated and self.attendees.filter(pk=user.pk).exists()

    @property
    def location_label(self):
        if self.space_id:
            base = f"{self.space.library.name} – {self.space.name}"
            return f"{base} ({self.location_note})" if self.location_note else base
        return self.location_note or "Location TBD"
