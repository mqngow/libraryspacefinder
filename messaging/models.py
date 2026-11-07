from django.conf import settings
from django.db import models

from spaces.models import display_name


class Conversation(models.Model):
    """A private direct-message thread only visible to its members."""

    title = models.CharField(max_length=200, blank=True)
    members = models.ManyToManyField(
        settings.AUTH_USER_MODEL,
        related_name="conversations",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-updated_at", "-pk"]

    def __str__(self):
        return self.title or f"Conversation #{self.pk}"

    def is_member(self, user):
        return user.is_authenticated and self.members.filter(pk=user.pk).exists()

    def label_for(self, viewer):
        if self.title:
            return self.title
        others = [
            display_name(u) for u in self.members.all() if u.pk != viewer.pk
        ]
        return ", ".join(others) if others else display_name(viewer)


class DirectMessage(models.Model):
    """A message inside a private conversation."""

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
    body = models.TextField("Message")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at", "pk"]

    def __str__(self):
        return f"Message from {self.sender} in {self.conversation_id}"

    @property
    def sender_label(self):
        return display_name(self.sender)

    @property
    def sender_is_admin(self):
        return self.sender.is_staff or self.sender.is_superuser
