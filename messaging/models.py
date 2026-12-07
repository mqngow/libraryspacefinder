
# Source / AI Citation
# Description: Conversation, encrypted DirectMessage, and ConversationReport models with username formatting
# AI Use: Updated with Google Antigravity (Gemini) on 2026-12-07.
#   Prompt: "Show usernames alongside display names in messaging and encrypt DirectMessage.body at rest with AES-256-GCM."

from django.conf import settings
from django.db import models

from spaces.models import display_name

from .encryption import EncryptedTextField


def format_user_label(user):
    """Show the user's display name alongside @username so lookalikes stay distinct."""
    name = display_name(user)
    username = getattr(user, "username", "")
    if not username:
        return name
    if name == username:
        return f"@{username}"
    return f"{name} (@{username})"


class Conversation(models.Model):
    """A conversation thread: either private to its members or open to all users."""

    title = models.CharField(max_length=200, blank=True)
    is_broadcast = models.BooleanField(
        "Open to all users",
        default=False,
        help_text="When checked, all signed-in users can view and participate in this conversation.",
    )
    members = models.ManyToManyField(
        settings.AUTH_USER_MODEL,
        related_name="conversations",
        blank=True,
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-updated_at", "-pk"]

    def __str__(self):
        return self.title or f"Conversation #{self.pk}"

    def is_member(self, user):
        if not user.is_authenticated:
            return False
        return self.is_broadcast or self.members.filter(pk=user.pk).exists()

    def label_for(self, viewer):
        if self.title:
            return self.title
        others = [
            format_user_label(u) for u in self.members.all() if u.pk != viewer.pk
        ]
        return ", ".join(others) if others else format_user_label(viewer)


class DirectMessage(models.Model):
    """A message inside a conversation."""

    conversation = models.ForeignKey(
        Conversation,
        on_delete=models.CASCADE,
        related_name="messages",
    )
    sender = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="sent_messages",
    )
    body = EncryptedTextField("Message")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at", "pk"]

    def __str__(self):
        return f"Message from {self.sender} in {self.conversation_id}"

    @property
    def sender_label(self):
        return format_user_label(self.sender)

    @property
    def sender_is_admin(self):
        return self.sender.is_staff or self.sender.is_superuser


class ConversationReport(models.Model):
    """A user-submitted report about a spam or inappropriate public conversation."""

    class Status(models.TextChoices):
        OPEN = "open", "Open"
        DISMISSED = "dismissed", "Dismissed"
        RESOLVED = "resolved", "Resolved"

    conversation = models.ForeignKey(
        Conversation,
        on_delete=models.CASCADE,
        related_name="moderation_reports",
        limit_choices_to={"is_broadcast": True},
    )
    reporter = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="conversation_reports",
    )
    reason = models.TextField(
        "Reason for report",
        max_length=2000,
    )
    status = models.CharField(
        "Moderation status",
        max_length=16,
        choices=Status.choices,
        default=Status.OPEN,
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-pk"]

    def __str__(self):
        return f"Report on {self.conversation}"
