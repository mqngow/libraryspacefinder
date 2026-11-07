from django.db import models


class Announcement(models.Model):
    """A notice from the administrators, shown to every visitor, signed in or not."""

    title = models.CharField(max_length=200)
    body = models.TextField("Message")
    is_published = models.BooleanField(
        "Published",
        default=True,
        help_text="Only published announcements appear on the site.",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-pk"]

    def __str__(self):
        return self.title
