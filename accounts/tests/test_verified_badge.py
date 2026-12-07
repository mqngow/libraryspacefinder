from allauth.account.models import EmailAddress
from django.contrib.auth import get_user_model
from django.contrib.auth.models import AnonymousUser
from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from accounts.models import is_uva_verified
from spaces.models import ConditionReply, ConditionReport, Library, Space

from .utils import GoogleLoginTestCase

User = get_user_model()
BADGE = "UVA verified"


class ProfileBadgeTests(GoogleLoginTestCase):
    """Signing in with a UVA Google account marks the profile as verified."""

    def test_uva_google_account_is_verified(self):
        self.sign_in_with_google(email="riley.reader@virginia.edu")

        profile = self.client.get(reverse("profile"))
        self.assertContains(profile, BADGE)
        self.assertContains(profile, "UVA Verification")
        self.assertContains(profile, "Verified @virginia.edu account")
        self.assertNotContains(profile, "Unverified email")

    def test_other_google_account_is_not_verified(self):
        self.sign_in_with_google(email="riley.reader@gmail.com")

        profile = self.client.get(reverse("profile"))
        self.assertNotContains(profile, BADGE)
        self.assertContains(profile, "Unverified email")
        self.assertContains(profile, "UVA Verification")

    def test_password_account_is_not_verified(self):
        self.client.force_login(
            User.objects.create_user(username="morgan", email="morgan@virginia.edu")
        )

        self.assertNotContains(self.client.get(reverse("profile")), BADGE)


    def test_anonymous_visitor_is_not_verified(self):
        self.assertFalse(is_uva_verified(AnonymousUser()))

class ThreadBadgeTests(TestCase):
    """The space page marks authors who verified a UVA address."""

    @classmethod
    def setUpTestData(cls):
        cls.space = Space.objects.create(
            library=Library.objects.create(name="Badge Library", location="1 Test Way"),
            name="Badge Room",
            space_type=Space.SpaceType.STUDY_ROOM,
            floor="1",
            capacity=4,
        )
        verified = User.objects.create_user(username="riley", email="riley@virginia.edu")
        EmailAddress.objects.create(
            user=verified, email="riley@virginia.edu", verified=True, primary=True
        )
        unverified = User.objects.create_user(username="sam", email="sam@virginia.edu")
        EmailAddress.objects.create(
            user=unverified, email="sam@virginia.edu", verified=False, primary=True
        )
        cls.report = ConditionReport.objects.create(
            space=cls.space,
            author=verified,
            category=ConditionReport.Category.OTHER,
            body="Lamp is out.",
        )
        ConditionReply.objects.create(report=cls.report, author=unverified, body="Same here.")

    def test_only_the_verified_author_gets_the_badge(self):
        response = self.client.get(reverse("space_detail", args=[self.space.pk]))

        self.assertContains(response, BADGE, count=1)
        self.assertTrue(self.report.author_verified)
        self.assertFalse(self.report.replies.get().author_verified)

    def test_more_threads_do_not_add_queries(self):
        url = reverse("space_detail", args=[self.space.pk])
        with CaptureQueriesContext(connection) as one_thread:
            self.client.get(url)

        for username in ("lee", "kim"):
            author = User.objects.create_user(username=username)
            report = ConditionReport.objects.create(
                space=self.space,
                author=author,
                category=ConditionReport.Category.OTHER,
                body="Noisy.",
            )
            ConditionReply.objects.create(report=report, author=author, body="Still noisy.")
        with CaptureQueriesContext(connection) as three_threads:
            self.client.get(url)

        self.assertEqual(len(one_thread), len(three_threads))
