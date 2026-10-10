import time
from unittest import mock
from urllib.parse import parse_qs, urlsplit

import jwt
from django.test import TestCase, override_settings
from django.urls import reverse

GOOGLE_CLIENT_ID = "test-client-id.apps.googleusercontent.com"

# Same shape as SOCIALACCOUNT_PROVIDERS in settings.py, with fixed fake
# credentials so the tests do not depend on GOOGLE_CLIENT_ID being set.
GOOGLE_PROVIDER = {
    "google": {
        "APP": {
            "client_id": GOOGLE_CLIENT_ID,
            "secret": "test-client-secret",
        },
        "SCOPE": ["profile", "email"],
    }
}

# The one call in the login flow that reaches Google's servers
TOKEN_EXCHANGE = (
    "allauth.socialaccount.providers.oauth2.client.OAuth2Client.get_access_token"
)


def query_params(url):
    """Return the query string of a URL as a dict of single values."""
    return {key: values[0] for key, values in parse_qs(urlsplit(url).query).items()}


@override_settings(SOCIALACCOUNT_PROVIDERS=GOOGLE_PROVIDER)
class GoogleLoginTestCase(TestCase):
    """TestCase that can sign a user in through the Google login flow.

    Only the token exchange with Google is faked. The redirect to Google, the
    callback, account creation and the session all run for real.
    """

    def sign_in_with_google(
        self,
        email="riley.reader@virginia.edu",
        first_name="Riley",
        last_name="Reader",
        uid="100000000000000000001",
    ):
        # Clicking "Log in with Google" stores a state value in the session
        # and sends it to Google, which hands it back on the callback.
        start = self.client.post(reverse("google_login"))
        state = query_params(start["Location"])["state"]

        # Google answers the token exchange with an ID token describing the
        # account. allauth reads the profile from it without calling Google.
        now = int(time.time())
        id_token = jwt.encode(
            {
                "iss": "https://accounts.google.com",
                "aud": GOOGLE_CLIENT_ID,
                "sub": uid,
                "iat": now,
                "exp": now + 3600,
                "email": email,
                "email_verified": True,
                "given_name": first_name,
                "family_name": last_name,
                "name": f"{first_name} {last_name}",
            },
            "test-signing-key-that-google-never-sees",
            algorithm="HS256",
        )
        with mock.patch(
            TOKEN_EXCHANGE,
            return_value={"access_token": "test-access-token", "id_token": id_token},
        ):
            return self.client.get(
                reverse("google_callback"), {"code": "test-code", "state": state}
            )
