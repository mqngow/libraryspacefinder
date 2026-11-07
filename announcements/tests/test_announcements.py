from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from announcements.models import Announcement

User = get_user_model()


class PublicAnnouncementTests(TestCase):
    """Administrators post announcements that every visitor sees, signed in or not."""

    @classmethod
    def setUpTestData(cls):
        Announcement.objects.create(
            title="Clemons closes early Friday",
            body="Clemons Library closes at 6 p.m. this Friday.",
        )
        Announcement.objects.create(
            title="Draft notice",
            body="Not ready yet.",
            is_published=False,
        )

    def test_logged_out_visitor_sees_it_on_the_home_page(self):
        response = self.client.get(reverse("home"))

        self.assertContains(response, "Clemons closes early Friday")
        self.assertContains(response, "Clemons Library closes at 6 p.m. this Friday.")

    def test_logged_out_visitor_sees_it_on_the_login_page(self):
        response = self.client.get(reverse("account_login"))

        self.assertContains(response, "Clemons closes early Friday")

    def test_it_shows_on_the_spaces_listing(self):
        response = self.client.get(reverse("space_list"))

        self.assertContains(response, "Clemons closes early Friday")

    def test_signed_in_student_sees_it(self):
        self.client.force_login(User.objects.create_user(username="riley"))

        response = self.client.get(reverse("home"))

        self.assertContains(response, "Clemons closes early Friday")

    def test_unpublished_announcement_is_hidden(self):
        response = self.client.get(reverse("home"))

        self.assertNotContains(response, "Draft notice")

    def test_body_is_escaped_and_keeps_line_breaks(self):
        Announcement.objects.create(
            title="Line breaks",
            body="<script>alert(1)</script>\nSecond line",
        )

        response = self.client.get(reverse("home"))

        self.assertNotContains(response, "<script>alert(1)</script>")
        self.assertContains(
            response, "&lt;script&gt;alert(1)&lt;/script&gt;<br>Second line"
        )

    def test_banner_shows_only_the_five_newest(self):
        for number in range(1, 7):
            Announcement.objects.create(title=f"Notice number {number}", body="Details.")

        response = self.client.get(reverse("home"))

        self.assertContains(response, "<h2>Notice number 6</h2>")
        self.assertContains(response, "<h2>Notice number 2</h2>")
        self.assertNotContains(response, "<h2>Notice number 1</h2>")
        self.assertNotContains(response, "Clemons closes early Friday")


class AnnouncementAdminTests(TestCase):
    """Administrators post announcements through the Django admin."""

    def setUp(self):
        self.add_url = reverse("admin:announcements_announcement_add")

    def test_administrator_can_post_an_announcement(self):
        self.client.force_login(
            User.objects.create_superuser(username="admin", password="unused-password")
        )
        self.assertEqual(self.client.get(self.add_url).status_code, 200)

        self.client.post(
            self.add_url,
            {"title": "Finals hours", "body": "Libraries stay open late.", "is_published": "on"},
        )

        self.assertTrue(Announcement.objects.filter(title="Finals hours").exists())
        self.client.logout()
        self.assertContains(self.client.get(reverse("home")), "Finals hours")

    def test_student_is_sent_to_the_admin_login(self):
        self.client.force_login(User.objects.create_user(username="riley"))

        response = self.client.get(self.add_url)

        self.assertEqual(response.status_code, 302)
        self.assertTrue(response["Location"].startswith(reverse("admin:login")))
