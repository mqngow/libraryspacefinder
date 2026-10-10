from allauth.socialaccount.models import SocialAccount
from django.conf import settings
from django.contrib import auth
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from .utils import GOOGLE_CLIENT_ID, GoogleLoginTestCase, query_params

User = get_user_model()


class LoginTests(GoogleLoginTestCase):
    def test_home_offers_google_login_to_anonymous_visitors(self):
        response = self.client.get(reverse("home"))

        self.assertContains(response, "Log in with Google")
        self.assertContains(response, f'action="{reverse("google_login")}"')
        self.assertNotContains(response, "Log out")
        self.assertNotContains(response, reverse("profile"))

    def test_login_button_sends_the_visitor_to_google(self):
        response = self.client.post(reverse("google_login"))

        self.assertEqual(response.status_code, 302)
        self.assertTrue(response["Location"].startswith("https://accounts.google.com/"))
        params = query_params(response["Location"])
        self.assertEqual(params["client_id"], GOOGLE_CLIENT_ID)
        self.assertEqual(
            params["redirect_uri"],
            "http://testserver" + reverse("google_callback"),
        )
        self.assertEqual(set(params["scope"].split()), {"profile", "email"})

    def test_callback_url_is_https_behind_the_heroku_proxy(self):
        # Heroku terminates HTTPS and forwards plain HTTP with these headers.
        # Google only accepts the https callback URL registered for the app.
        response = self.client.post(
            reverse("google_login"),
            headers={
                "host": "library-space-finder.herokuapp.com",
                "x-forwarded-proto": "https",
            },
        )

        params = query_params(response["Location"])
        self.assertEqual(
            params["redirect_uri"],
            "https://library-space-finder.herokuapp.com" + reverse("google_callback"),
        )

    def test_google_sign_in_creates_an_account_and_signs_in(self):
        response = self.sign_in_with_google(
            email="riley.reader@virginia.edu",
            first_name="Riley",
            last_name="Reader",
        )

        self.assertRedirects(response, settings.LOGIN_REDIRECT_URL)
        user = User.objects.get(email="riley.reader@virginia.edu")
        self.assertEqual(user.get_full_name(), "Riley Reader")
        self.assertTrue(
            SocialAccount.objects.filter(user=user, provider="google").exists()
        )
        self.assertEqual(auth.get_user(self.client), user)

        home = self.client.get(reverse("home"))
        self.assertContains(home, "Signed in as riley.reader@virginia.edu")

    def test_returning_google_user_gets_the_same_account(self):
        self.sign_in_with_google()
        self.client.post(reverse("account_logout"))

        response = self.sign_in_with_google()

        self.assertRedirects(response, settings.LOGIN_REDIRECT_URL)
        self.assertEqual(User.objects.count(), 1)
        self.assertTrue(auth.get_user(self.client).is_authenticated)

    def test_cancelling_at_google_signs_nobody_in(self):
        start = self.client.post(reverse("google_login"))
        state = query_params(start["Location"])["state"]

        response = self.client.get(
            reverse("google_callback"), {"error": "access_denied", "state": state}
        )

        self.assertRedirects(response, reverse("socialaccount_login_cancelled"))
        self.assertFalse(auth.get_user(self.client).is_authenticated)
        self.assertEqual(User.objects.count(), 0)

    def test_login_page_offers_google(self):
        # Pages behind login_required send visitors here.
        response = self.client.get(settings.LOGIN_URL)

        self.assertContains(response, reverse("google_login"))


class LogoutTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="riley", email="riley.reader@virginia.edu"
        )
        self.client.force_login(self.user)

    def test_home_shows_who_is_signed_in_with_a_logout_button(self):
        response = self.client.get(reverse("home"))

        self.assertContains(response, "Signed in as riley.reader@virginia.edu")
        self.assertContains(response, f'action="{reverse("account_logout")}"')
        self.assertNotContains(response, "Log in with Google")

    def test_logout_ends_the_session_and_returns_home(self):
        response = self.client.post(reverse("account_logout"))

        self.assertRedirects(response, reverse("home"))
        self.assertFalse(auth.get_user(self.client).is_authenticated)
        self.assertContains(self.client.get(reverse("home")), "Log in with Google")

    def test_opening_the_logout_url_does_not_sign_out(self):
        # Only the POST from the logout button ends the session, so a link or
        # image pointing at this URL cannot sign someone out.
        response = self.client.get(reverse("account_logout"))

        self.assertEqual(response.status_code, 200)
        self.assertTrue(auth.get_user(self.client).is_authenticated)

    def test_profile_is_locked_again_after_logout(self):
        self.client.post(reverse("account_logout"))

        response = self.client.get(reverse("profile"))

        self.assertRedirects(
            response, f"{settings.LOGIN_URL}?next={reverse('profile')}"
        )
