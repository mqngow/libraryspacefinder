# Source / AI Citation
# Description: Study groups, course sessions, partner listings, and Silent Working / Accountability tags
# AI Use: Updated with Google Antigravity (Gemini) on 2026-12-07.
#   Prompt: "Add Silent Working / Accountability tags for study groups and study sessions."

import re

from django.conf import settings
from django.db import models

from messaging.models import Conversation, DirectMessage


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
    is_silent_working = models.BooleanField(
        "Silent working / Accountability",
        default=False,
    )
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
        SILENT_WORK = "silent_work", "Silent working / Accountability"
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


class StudyPartnerListing(models.Model):
    """A student's active listing indicating they want study partners for a course."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="partner_listings",
    )
    course_code = models.CharField("Course code", max_length=32)
    course_name = models.CharField("Course name", max_length=200, blank=True)
    focus = models.CharField(
        "Study focus (optional)", max_length=200, blank=True
    )
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-pk"]
        constraints = [
            models.UniqueConstraint(
                fields=["user", "course_code"],
                name="unique_partner_listing_per_course",
            )
        ]

    def __str__(self):
        return f"{self.user} – {self.course_code}"

    def save(self, *args, **kwargs):
        self.course_code = normalize_course_code(self.course_code)
        super().save(*args, **kwargs)


class StudyInvitation(models.Model):
    """An in-app invitation to study together or join a course group/session."""

    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        ACCEPTED = "accepted", "Accepted"
        DECLINED = "declined", "Declined"

    sender = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="sent_study_invitations",
    )
    recipient = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="received_study_invitations",
    )
    course_code = models.CharField("Course code", max_length=32)
    group = models.ForeignKey(
        StudyGroup,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="invitations",
    )
    session = models.ForeignKey(
        StudySession,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="invitations",
    )
    conversation = models.ForeignKey(
        "messaging.Conversation",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="study_invitations",
    )
    message = models.TextField(max_length=1000, blank=True)
    status = models.CharField(
        max_length=16,
        choices=Status.choices,
        default=Status.PENDING,
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-pk"]

    def __str__(self):
        return f"Invite from {self.sender} to {self.recipient} ({self.course_code})"

    def save(self, *args, **kwargs):
        self.course_code = normalize_course_code(self.course_code)
        super().save(*args, **kwargs)


def send_study_invitation(
    sender, recipient, course_code, group=None, session=None, message=""
):
    """Create a StudyInvitation and open a private DM thread to coordinate details."""
    if sender.pk == recipient.pk:
        return None

    code = normalize_course_code(course_code)
    existing = StudyInvitation.objects.filter(
        sender=sender,
        recipient=recipient,
        course_code=code,
        group=group,
        session=session,
        status=StudyInvitation.Status.PENDING,
    ).first()
    if existing is not None:
        return existing

    clean_note = (message or "").strip()
    if session is not None:
        conv_title = f"Study Invite ({code}): {session.title}"[:200]
        when_str = session.starts_at.strftime("%b %d, %Y %I:%M %p")
        dm_body = (
            f"You're invited to a {code} study session: {session.title} "
            f"({when_str}, {session.location_label})."
        )
    elif group is not None:
        conv_title = f"Study Invite ({code}): {group.name}"[:200]
        dm_body = f"You're invited to join the {code} study group: {group.name}."
    else:
        conv_title = f"Study Partner Invite ({code})"[:200]
        dm_body = f"Hi! Would you like to coordinate a {code} study session together?"

    if clean_note:
        dm_body = f"{dm_body}\n\n{clean_note}"

    conversation = Conversation.objects.create(title=conv_title)
    conversation.members.add(sender, recipient)
    DirectMessage.objects.create(
        conversation=conversation,
        sender=sender,
        body=dm_body,
    )

    return StudyInvitation.objects.create(
        sender=sender,
        recipient=recipient,
        course_code=code,
        group=group,
        session=session,
        conversation=conversation,
        message=clean_note,
    )
