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
