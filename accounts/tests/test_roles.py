from django.contrib import auth
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from .utils import GoogleLoginTestCase

User = get_user_model()

PASSWORD = "correct-horse-battery-staple"


class RoleDisplayTests(GoogleLoginTestCase):
    """The profile page labels every account with a role.

    Roles currently come from Django's is_staff and is_superuser flags.
    """

    ROLES = {"Student", "Staff", "Administrator"}

    def assert_profile_shows_role(self, role):
        response = self.client.get(reverse("profile"))

        self.assertContains(response, role)
        for other in self.ROLES - {role}:
            self.assertNotContains(response, other)

    def test_regular_user_is_a_student(self):
        self.client.force_login(User.objects.create_user(username="riley"))

        self.assert_profile_shows_role("Student")

    def test_staff_user_is_staff(self):
        self.client.force_login(
            User.objects.create_user(username="morgan", is_staff=True)
        )

        self.assert_profile_shows_role("Staff")

    def test_superuser_is_an_administrator(self):
        self.client.force_login(User.objects.create_superuser(username="casey"))

        self.assert_profile_shows_role("Administrator")

    def test_new_google_account_starts_as_a_student(self):
        self.sign_in_with_google(email="riley.reader@virginia.edu")

        user = User.objects.get(email="riley.reader@virginia.edu")
        self.assertFalse(user.is_staff)
        self.assertFalse(user.is_superuser)
        self.assert_profile_shows_role("Student")


class AdminPermissionTests(TestCase):
    """Only staff accounts may use the Django admin."""

    @classmethod
    def setUpTestData(cls):
        cls.student = User.objects.create_user(username="riley", password=PASSWORD)
        cls.staff = User.objects.create_user(
            username="morgan", password=PASSWORD, is_staff=True
        )
        cls.superuser = User.objects.create_superuser(
            username="casey", password=PASSWORD
        )

    def assert_sent_to_admin_login(self, response):
        self.assertRedirects(
            response, f"{reverse('admin:login')}?next={reverse('admin:index')}"
        )

    def test_anonymous_visitor_is_sent_to_the_admin_login(self):
        response = self.client.get(reverse("admin:index"))

        self.assert_sent_to_admin_login(response)

    def test_student_cannot_open_the_admin(self):
        self.client.force_login(self.student)

        response = self.client.get(reverse("admin:index"))

        self.assert_sent_to_admin_login(response)

    def test_staff_can_open_the_admin(self):
        self.client.force_login(self.staff)

        response = self.client.get(reverse("admin:index"))

        self.assertEqual(response.status_code, 200)

    def test_superuser_can_open_the_admin(self):
        self.client.force_login(self.superuser)

        response = self.client.get(reverse("admin:index"))

        self.assertEqual(response.status_code, 200)

    def test_admin_login_accepts_a_staff_password(self):
        response = self.client.post(
            reverse("admin:login"),
            {
                "username": "morgan",
                "password": PASSWORD,
                "next": reverse("admin:index"),
            },
        )

        self.assertRedirects(response, reverse("admin:index"))
        self.assertEqual(auth.get_user(self.client), self.staff)

    def test_admin_login_rejects_a_student_password(self):
        response = self.client.post(
            reverse("admin:login"),
            {
                "username": "riley",
                "password": PASSWORD,
                "next": reverse("admin:index"),
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertFalse(auth.get_user(self.client).is_authenticated)
