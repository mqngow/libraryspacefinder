from django.conf import settings
from django.db import models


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
