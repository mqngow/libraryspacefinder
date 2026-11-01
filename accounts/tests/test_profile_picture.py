import io
import shutil
import tempfile
from unittest import mock

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from PIL import Image

from accounts.models import Profile

User = get_user_model()
TEMP_MEDIA = tempfile.mkdtemp()


def png_upload(name="me.png", color="orange"):
    buffer = io.BytesIO()
    Image.new("RGB", (4, 4), color).save(buffer, format="PNG")
    return SimpleUploadedFile(name, buffer.getvalue(), content_type="image/png")


@override_settings(
    MEDIA_ROOT=TEMP_MEDIA,
    STORAGES={
        "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
        "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
    },
)
class ProfilePictureTests(TestCase):
    """Signed-in users can upload a profile picture to their account."""

    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(TEMP_MEDIA, ignore_errors=True)

    def setUp(self):
        self.user = User.objects.create_user(username="riley")
        self.client.force_login(self.user)
        self.upload_url = reverse("profile_picture_upload")

    def test_anonymous_visitor_cannot_upload(self):
        self.client.logout()

        response = self.client.post(self.upload_url, {"picture": png_upload()})

        self.assertEqual(response.status_code, 302)
        self.assertFalse(Profile.objects.filter(picture__gt="").exists())

    def test_upload_requires_post(self):
        response = self.client.get(self.upload_url)

        self.assertEqual(response.status_code, 405)

    def test_profile_page_shows_upload_form_without_a_picture(self):
        response = self.client.get(reverse("profile"))

        self.assertContains(response, f'action="{self.upload_url}"')
        self.assertContains(response, 'enctype="multipart/form-data"')

    def test_upload_saves_picture_and_shows_it(self):
        response = self.client.post(
            self.upload_url, {"picture": png_upload()}, follow=True
        )

        self.assertRedirects(response, reverse("profile"))
        profile = Profile.objects.get(user=self.user)
        self.assertTrue(profile.picture.name.startswith("profile_pictures/"))
        self.assertTrue(profile.picture.storage.exists(profile.picture.name))
        self.assertContains(response, profile.picture.url)
        self.assertContains(response, "Profile picture uploaded.")

    def test_missing_file_is_rejected(self):
        response = self.client.post(self.upload_url, {})

        self.assertEqual(response.status_code, 200)
        self.assertFalse(Profile.objects.get(user=self.user).picture)

    def test_non_image_upload_is_rejected(self):
        bogus = SimpleUploadedFile("notes.png", b"not an image", content_type="image/png")

        response = self.client.post(self.upload_url, {"picture": bogus})

        self.assertEqual(response.status_code, 200)
        self.assertFalse(Profile.objects.get(user=self.user).picture)

    def test_oversized_upload_is_rejected(self):
        with mock.patch("accounts.forms.PICTURE_MAX_BYTES", 10):
            response = self.client.post(self.upload_url, {"picture": png_upload()})

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Keep the picture under 5 MB.")

    def test_picture_belongs_only_to_the_uploader(self):
        other = User.objects.create_user(username="morgan")

        self.client.post(self.upload_url, {"picture": png_upload()})

        self.assertTrue(Profile.objects.get(user=self.user).picture)
        self.assertFalse(Profile.objects.filter(user=other, picture__gt="").exists())

    def test_deleting_user_removes_picture_from_storage(self):
        self.client.post(self.upload_url, {"picture": png_upload()})
        profile = Profile.objects.get(user=self.user)
        storage, name = profile.picture.storage, profile.picture.name

        profile.delete()

        self.assertFalse(storage.exists(name))

    def test_profile_page_offers_to_change_an_existing_picture(self):
        self.client.post(self.upload_url, {"picture": png_upload()})

        response = self.client.get(reverse("profile"))

        self.assertContains(response, f'action="{self.upload_url}"')
        self.assertContains(response, "Change picture")

    def test_changing_picture_replaces_it_and_removes_the_old_file(self):
        self.client.post(self.upload_url, {"picture": png_upload("old.png")})
        old = Profile.objects.get(user=self.user).picture
        storage, old_name = old.storage, old.name

        response = self.client.post(
            self.upload_url,
            {"picture": png_upload("new.png", color="blue")},
            follow=True,
        )

        new = Profile.objects.get(user=self.user).picture
        self.assertNotEqual(new.name, old_name)
        self.assertTrue(storage.exists(new.name))
        self.assertFalse(storage.exists(old_name))
        self.assertContains(response, new.url)
        self.assertContains(response, "Profile picture changed.")

    def test_invalid_change_keeps_the_current_picture(self):
        self.client.post(self.upload_url, {"picture": png_upload()})
        current = Profile.objects.get(user=self.user).picture
        bogus = SimpleUploadedFile("notes.png", b"not an image", content_type="image/png")

        response = self.client.post(self.upload_url, {"picture": bogus})

        self.assertEqual(response.status_code, 200)
        self.assertEqual(Profile.objects.get(user=self.user).picture.name, current.name)
        self.assertTrue(current.storage.exists(current.name))
        self.assertContains(response, current.url)
