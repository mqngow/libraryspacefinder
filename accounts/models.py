from django.conf import settings
from django.db import models

UVA_EMAIL_DOMAIN = "@virginia.edu"


def is_uva_verified(user):
    """True when the user has a verified @virginia.edu address, which Google
    sign-in with a UVA account records."""
    if not user.is_authenticated:
        return False
    # .all() so a prefetch of emailaddress_set is reused instead of a new query.
    return any(
        address.verified and address.email.lower().endswith(UVA_EMAIL_DOMAIN)
        for address in user.emailaddress_set.all()
    )


class Profile(models.Model):
    """Extra per-user data, such as the profile picture."""

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="profile",
    )
    # Stored in S3 in production (see STORAGES in settings.py), locally otherwise.
    picture = models.ImageField(
        "Profile picture", upload_to="profile_pictures/", blank=True
    )

    def __str__(self):
        return f"Profile for {self.user}"

    @classmethod
    def for_user(cls, user):
        profile, _ = cls.objects.get_or_create(user=user)
        return profile

    def delete(self, *args, **kwargs):
        # Remove the uploaded picture from storage (S3 or local) along with the row.
        if self.picture:
            self.picture.delete(save=False)
        return super().delete(*args, **kwargs)


class KarmaAward(models.Model):
    """Points granted when a signed-in crowd report is confirmed."""

    class Reason(models.TextChoices):
        VERIFIED_CROWD_REPORT = "verified_crowd_report", "Verified crowd report"

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="karma_awards",
    )
    library = models.ForeignKey(
        "spaces.Library",
        on_delete=models.CASCADE,
        related_name="karma_awards",
    )
    rating = models.OneToOneField(
        "spaces.CrowdRating",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="karma_award",
    )
    points = models.PositiveIntegerField()
    reason = models.CharField(max_length=32, choices=Reason.choices)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-pk"]

    def __str__(self):
        return f"{self.points} karma for {self.user}"
