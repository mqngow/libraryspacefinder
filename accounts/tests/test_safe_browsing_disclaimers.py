from django.test import TestCase, override_settings
from django.urls import reverse


class SafeBrowsingDisclaimersTests(TestCase):
    """Pages identify themselves as an unofficial CS 3240 student project and support Google verification."""

    def test_public_pages_include_student_project_disclaimer(self):
        for url in (reverse("home"), reverse("account_login")):
            response = self.client.get(url)
            self.assertEqual(response.status_code, 200)
            self.assertContains(response, "CS 3240")
            self.assertContains(
                response,
                "Not affiliated with or endorsed by the University of Virginia",
            )

    def test_auth_pages_warn_not_to_use_uva_netbadge_password(self):
        for url in (reverse("account_login"), reverse("account_signup")):
            response = self.client.get(url)
            self.assertEqual(response.status_code, 200)
            self.assertContains(response, "UVA NetBadge password")

    def test_google_site_verification_meta_tag_is_optional(self):
        default_response = self.client.get(reverse("home"))
        self.assertNotContains(default_response, 'name="google-site-verification"')

        with override_settings(GOOGLE_SITE_VERIFICATION="test-token-123"):
            verified_response = self.client.get(reverse("home"))
            self.assertContains(
                verified_response,
                '<meta name="google-site-verification" content="test-token-123">',
            )
