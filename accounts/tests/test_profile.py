from django.conf import settings
from django.contrib.auth import get_user_model
from django.urls import reverse
from django.utils import timezone
from django.utils.formats import date_format

from .utils import GoogleLoginTestCase

User = get_user_model()


class ProfilePageTests(GoogleLoginTestCase):
    def sign_in(self, **fields):
        user = User.objects.create_user(**fields)
        self.client.force_login(user)
        return user

    def test_anonymous_visitor_is_sent_to_login(self):
        response = self.client.get(reverse("profile"))

        self.assertRedirects(
            response, f"{settings.LOGIN_URL}?next={reverse('profile')}"
        )

    def test_signed_in_user_gets_the_profile_page(self):
        self.sign_in(username="riley")

        response = self.client.get(reverse("profile"))

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "accounts/profile.html")

    def test_shows_account_details(self):
        user = self.sign_in(
            username="rreader7",
            email="riley.reader@virginia.edu",
            first_name="Riley",
            last_name="Reader",
        )

        response = self.client.get(reverse("profile"))

        self.assertContains(response, "Riley Reader")
        self.assertContains(response, "riley.reader@virginia.edu")
        self.assertContains(response, "rreader7")
        joined = date_format(timezone.localtime(user.date_joined), "F j, Y")
        self.assertContains(response, joined)
        self.assertContains(response, "Active")

    def test_falls_back_when_name_and_email_are_missing(self):
        self.sign_in(username="riley")

        response = self.client.get(reverse("profile"))

        # The username stands in for the full name in the header and the grid
        self.assertContains(response, "<h2>riley</h2>", html=True)
        self.assertContains(response, "No email provided")
        self.assertContains(response, "Not provided")

    def test_shows_only_the_signed_in_users_details(self):
        User.objects.create_user(
            username="morgan",
            email="morgan.shelver@virginia.edu",
            first_name="Morgan",
            last_name="Shelver",
        )
        self.sign_in(username="riley", email="riley.reader@virginia.edu")

        response = self.client.get(reverse("profile"))

        self.assertContains(response, "riley.reader@virginia.edu")
        self.assertNotContains(response, "morgan")
        self.assertNotContains(response, "Shelver")

    def test_escapes_names(self):
        # Names come from Google accounts, so they are untrusted input
        self.sign_in(username="riley", first_name="<script>alert(1)</script>")

        response = self.client.get(reverse("profile"))

        self.assertNotContains(response, "<script>alert(1)</script>")
        self.assertContains(response, "&lt;script&gt;alert(1)&lt;/script&gt;")

    def test_home_links_to_the_profile_when_signed_in(self):
        self.sign_in(username="riley")

        response = self.client.get(reverse("home"))

        self.assertContains(response, f'href="{reverse("profile")}"')

    def test_google_account_details_appear_on_the_profile(self):
        self.sign_in_with_google(
            email="riley.reader@virginia.edu",
            first_name="Riley",
            last_name="Reader",
        )

        response = self.client.get(reverse("profile"))

        self.assertContains(response, "Riley Reader")
        self.assertContains(response, "riley.reader@virginia.edu")

    def test_user_can_delete_own_account_and_uploaded_picture(self):
        import shutil
        import tempfile
        from django.core.files.uploadedfile import SimpleUploadedFile
        from django.test import override_settings
        from accounts.models import Profile

        temp_dir = tempfile.mkdtemp()
        try:
            with override_settings(
                MEDIA_ROOT=temp_dir,
                STORAGES={
                    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
                    "staticfiles": {
                        "BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"
                    },
                },
            ):
                delete_url = reverse("profile_delete")
                anon = self.client.post(delete_url)
                self.assertRedirects(anon, f"{settings.LOGIN_URL}?next={delete_url}")

                user = self.sign_in(username="tempuser", email="temp@virginia.edu")
                profile = Profile.for_user(user)
                profile.picture.save(
                    "avatar.png",
                    SimpleUploadedFile("avatar.png", b"imgbytes", content_type="image/png"),
                )
                picture_name = profile.picture.name
                self.assertTrue(profile.picture.storage.exists(picture_name))

                self.assertEqual(self.client.get(delete_url).status_code, 405)

                profile_page = self.client.get(reverse("profile"))
                self.assertContains(profile_page, "Delete Account")

                resp = self.client.post(delete_url, follow=True)
                self.assertRedirects(resp, reverse("home"))
                self.assertContains(resp, "Your account has been deleted.")
                self.assertFalse(User.objects.filter(pk=user.pk).exists())
                self.assertFalse(Profile.objects.filter(pk=profile.pk).exists())
                self.assertFalse(profile.picture.storage.exists(picture_name))
                self.assertNotIn("_auth_user_id", self.client.session)
        finally:
            shutil.rmtree(temp_dir, ignore_errors=True)
