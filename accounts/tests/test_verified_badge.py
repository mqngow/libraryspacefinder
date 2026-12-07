from django.contrib.admin.sites import AdminSite
from django.contrib.auth import get_user_model
from django.contrib.auth.models import AnonymousUser
from django.db import connection
from django.test import RequestFactory, TestCase
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from accounts.admin import ProfileAdmin, UserAdmin
from accounts.models import Profile, is_verified_user
from spaces.models import ConditionReply, ConditionReport, Library, Space

from .utils import GoogleLoginTestCase

User = get_user_model()
BADGE = '<span class="verified">Verified</span>'


class ProfileBadgeTests(GoogleLoginTestCase):
    """Administrators manage account verification rather than verifying automatically via Google email."""

    def test_google_account_starts_unverified_until_admin_verifies(self):
        self.sign_in_with_google(email="riley.reader@virginia.edu")
        user = User.objects.get(email="riley.reader@virginia.edu")

        profile = self.client.get(reverse("profile"))
        self.assertContains(profile, '<span class="unverified-badge">Unverified</span>', html=True)
        self.assertContains(profile, "Message an administrator")
        self.assertNotContains(profile, '<span class="role-badge">Verified</span>', html=True)

        Profile.objects.filter(user=user).update(is_verified=True)
        verified_profile = self.client.get(reverse("profile"))
        self.assertContains(verified_profile, '<span class="role-badge">Verified</span>', html=True)
        self.assertContains(verified_profile, "Verified account")
        self.assertNotContains(verified_profile, "Unverified")

    def test_password_account_starts_unverified(self):
        self.client.force_login(
            User.objects.create_user(username="morgan", email="morgan@virginia.edu")
        )

        profile = self.client.get(reverse("profile"))
        self.assertContains(profile, '<span class="unverified-badge">Unverified</span>', html=True)
        self.assertNotContains(profile, '<span class="role-badge">Verified</span>', html=True)

    def test_anonymous_visitor_is_not_verified(self):
        self.assertFalse(is_verified_user(AnonymousUser()))

    def test_admin_actions_can_verify_unverify_and_ban_users(self):
        user = User.objects.create_user(username="taylor", email="taylor@virginia.edu")
        prof = Profile.for_user(user)
        staff = User.objects.create_superuser(username="admin_mod", password="pw")
        request = RequestFactory().post("/admin/")
        request.user = staff

        profile_admin = ProfileAdmin(Profile, AdminSite())
        profile_admin.verify_accounts(request, Profile.objects.filter(pk=prof.pk))
        prof.refresh_from_db()
        self.assertTrue(prof.is_verified)

        profile_admin.unverify_accounts(request, Profile.objects.filter(pk=prof.pk))
        prof.refresh_from_db()
        self.assertFalse(prof.is_verified)

        user_admin = UserAdmin(User, AdminSite())
        user_admin.ban_users(request, User.objects.filter(pk=user.pk))
        user.refresh_from_db()
        self.assertFalse(user.is_active)

        user_admin.unban_users(request, User.objects.filter(pk=user.pk))
        user.refresh_from_db()
        self.assertTrue(user.is_active)


class ThreadBadgeTests(TestCase):
    """The space page marks authors whose profile an administrator verified."""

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
        Profile.objects.create(user=verified, is_verified=True)
        unverified = User.objects.create_user(username="sam", email="sam@virginia.edu")
        Profile.objects.create(user=unverified, is_verified=False)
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
