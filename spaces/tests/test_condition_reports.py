from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from spaces.models import ConditionReply, ConditionReport, Library, Space

User = get_user_model()


class ConditionReportTests(TestCase):
    """Signed-in users can start a condition thread on a space and reply under it."""

    @classmethod
    def setUpTestData(cls):
        cls.library = Library.objects.create(
            name="Message Library",
            location="1 Thread Lane",
        )
        cls.space = Space.objects.create(
            library=cls.library,
            name="Thread Room",
            space_type=Space.SpaceType.STUDY_ROOM,
            floor="2",
            capacity=6,
            description="A room with outlets and a whiteboard.",
        )
        cls.other = Space.objects.create(
            library=cls.library,
            name="Quiet Corner",
            space_type=Space.SpaceType.QUIET_AREA,
            floor="1",
            capacity=8,
        )
        cls.student = User.objects.create_user(
            username="riley",
            email="riley@virginia.edu",
            first_name="Riley",
            last_name="Reader",
        )
        cls.other_student = User.objects.create_user(
            username="jordan",
            email="jordan@virginia.edu",
            first_name="Jordan",
            last_name="Lee",
        )

    def test_anyone_can_open_a_space_and_its_threads(self):
        report = ConditionReport.objects.create(
            space=self.space,
            author=self.student,
            category=ConditionReport.Category.CLEANLINESS,
            body="Tables are sticky.",
        )
        ConditionReply.objects.create(
            report=report,
            author=self.other_student,
            body="I wiped them down.",
        )

        response = self.client.get(reverse("space_detail", args=[self.space.pk]))

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "spaces/space_detail.html")
        self.assertContains(response, "Thread Room")
        self.assertContains(response, "Message Library")
        self.assertContains(response, "1 Thread Lane")
        self.assertContains(response, "Tables are sticky.")
        self.assertContains(response, "I wiped them down.")
        self.assertContains(response, "Riley Reader")
        self.assertContains(response, "Jordan Lee")
        self.assertContains(response, "Cleanliness")
        self.assertContains(response, "Sign in")
        self.assertNotContains(response, "Post thread")

    def test_empty_space_says_there_are_no_reports(self):
        response = self.client.get(reverse("space_detail", args=[self.space.pk]))

        self.assertContains(response, "No condition reports yet.")

    def test_unknown_space_is_not_found(self):
        response = self.client.get(reverse("space_detail", args=[999999]))

        self.assertEqual(response.status_code, 404)

    def test_listing_links_to_each_space_thread(self):
        ConditionReport.objects.create(
            space=self.space,
            author=self.student,
            category=ConditionReport.Category.OTHER,
            body="The room is cold.",
        )
        ConditionReport.objects.create(
            space=self.space,
            author=self.other_student,
            category=ConditionReport.Category.CLEANLINESS,
            body="Cups left on the table.",
        )

        response = self.client.get(reverse("space_list"), {"q": "Thread Room"})
        page = response.content.decode()

        self.assertContains(
            response,
            f'href="{reverse("space_detail", args=[self.space.pk])}"',
        )
        self.assertContains(response, "Condition reports (2)")
        self.assertEqual(page.count(">Thread Room<"), 1)

    def test_anonymous_post_and_reply_require_sign_in(self):
        report_url = reverse("condition_report_create", args=[self.space.pk])
        posted = self.client.post(
            report_url,
            {"category": "cleanliness", "body": "Sticky tables."},
        )

        self.assertEqual(posted.status_code, 302)
        self.assertIn("/accounts/login/", posted.url)
        self.assertEqual(ConditionReport.objects.count(), 0)

        report = ConditionReport.objects.create(
            space=self.space,
            author=self.student,
            category=ConditionReport.Category.CLEANLINESS,
            body="Sticky tables.",
        )
        replied = self.client.post(
            reverse("condition_reply", args=[self.space.pk, report.pk]),
            {"body": "On my way."},
        )

        self.assertEqual(replied.status_code, 302)
        self.assertIn("/accounts/login/", replied.url)
        self.assertEqual(report.replies.count(), 0)

    def test_user_can_start_a_thread_and_it_persists(self):
        self.client.force_login(self.student)
        response = self.client.post(
            reverse("condition_report_create", args=[self.space.pk]),
            {
                "category": ConditionReport.Category.BROKEN_OUTLET,
                "body": "  The outlet by the window is dead.  ",
            },
        )

        report = ConditionReport.objects.get()
        self.assertEqual(report.space, self.space)
        self.assertEqual(report.author, self.student)
        self.assertEqual(report.category, ConditionReport.Category.BROKEN_OUTLET)
        self.assertEqual(report.body, "The outlet by the window is dead.")
        self.assertEqual(
            response.url,
            reverse("space_detail", args=[self.space.pk]) + f"#report-{report.pk}",
        )

        page = self.client.get(reverse("space_detail", args=[self.space.pk]))
        self.assertContains(page, "Condition report posted.")
        self.assertContains(page, "The outlet by the window is dead.")
        self.assertContains(page, "Broken outlet")
        self.assertContains(page, "Riley Reader")
        self.assertContains(page, "Post thread")

        other = self.client.get(reverse("space_detail", args=[self.other.pk]))
        self.assertNotContains(other, "The outlet by the window is dead.")

    def test_user_can_reply_under_a_report(self):
        report = ConditionReport.objects.create(
            space=self.space,
            author=self.student,
            category=ConditionReport.Category.MISSING_WHITEBOARD,
            body="Whiteboard markers are gone.",
        )
        self.client.force_login(self.other_student)
        response = self.client.post(
            reverse("condition_reply", args=[self.space.pk, report.pk]),
            {f"reply-{report.pk}-body": "  I left a spare set at the desk.  "},
        )

        reply = ConditionReply.objects.get()
        self.assertEqual(reply.report, report)
        self.assertEqual(reply.author, self.other_student)
        self.assertEqual(reply.body, "I left a spare set at the desk.")
        self.assertEqual(
            response.url,
            reverse("space_detail", args=[self.space.pk]) + f"#report-{report.pk}",
        )

        page = self.client.get(reverse("space_detail", args=[self.space.pk]))
        self.assertContains(page, "Reply posted.")
        self.assertContains(page, "Whiteboard markers are gone.")
        self.assertContains(page, "I left a spare set at the desk.")
        self.assertContains(page, "Jordan Lee")

    def test_reply_stays_under_its_own_thread(self):
        first = ConditionReport.objects.create(
            space=self.space,
            author=self.student,
            category=ConditionReport.Category.CLEANLINESS,
            body="Trash by the door.",
        )
        second = ConditionReport.objects.create(
            space=self.space,
            author=self.student,
            category=ConditionReport.Category.OTHER,
            body="Lights flicker.",
        )
        ConditionReply.objects.create(
            report=first,
            author=self.other_student,
            body="I can grab a bin.",
        )

        page = self.client.get(reverse("space_detail", args=[self.space.pk]))
        html = page.content.decode()
        first_at = html.index(f'id="report-{first.pk}"')
        second_at = html.index(f'id="report-{second.pk}"')
        reply_at = html.index("I can grab a bin.")

        self.assertLess(second_at, first_at)
        self.assertLess(first_at, reply_at)
        self.assertNotIn("I can grab a bin.", html[second_at:first_at])

    def test_cannot_reply_to_a_report_on_another_space(self):
        report = ConditionReport.objects.create(
            space=self.other,
            author=self.student,
            category=ConditionReport.Category.OTHER,
            body="Cold in here.",
        )
        self.client.force_login(self.other_student)
        response = self.client.post(
            reverse("condition_reply", args=[self.space.pk, report.pk]),
            {f"reply-{report.pk}-body": "Wrong room."},
        )

        self.assertEqual(response.status_code, 404)
        self.assertEqual(ConditionReply.objects.count(), 0)

    def test_blank_message_and_missing_condition_are_rejected(self):
        self.client.force_login(self.student)
        missing = self.client.post(
            reverse("condition_report_create", args=[self.space.pk]),
            {"category": "", "body": "The lights are out."},
        )
        blank = self.client.post(
            reverse("condition_report_create", args=[self.space.pk]),
            {"category": "cleanliness", "body": "   "},
        )

        self.assertEqual(missing.status_code, 200)
        self.assertContains(missing, "This field is required.")
        self.assertEqual(blank.status_code, 200)
        self.assertContains(blank, "Write a message.")
        self.assertEqual(ConditionReport.objects.count(), 0)

        report = ConditionReport.objects.create(
            space=self.space,
            author=self.student,
            category=ConditionReport.Category.CLEANLINESS,
            body="Real report.",
        )
        reply = self.client.post(
            reverse("condition_reply", args=[self.space.pk, report.pk]),
            {f"reply-{report.pk}-body": " "},
        )

        self.assertEqual(reply.status_code, 200)
        self.assertContains(reply, "Write a message.")
        self.assertEqual(report.replies.count(), 0)

    def test_overlong_message_is_rejected(self):
        self.client.force_login(self.student)

        response = self.client.post(
            reverse("condition_report_create", args=[self.space.pk]),
            {"category": "cleanliness", "body": "x" * 2001},
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Keep the message under 2,000 characters.")
        self.assertEqual(ConditionReport.objects.count(), 0)

    def test_report_and_reply_text_is_escaped(self):
        report = ConditionReport.objects.create(
            space=self.space,
            author=self.student,
            category=ConditionReport.Category.OTHER,
            body="<script>alert(1)</script>",
        )
        ConditionReply.objects.create(
            report=report,
            author=self.other_student,
            body="<img src=x onerror=alert(1)>",
        )

        response = self.client.get(reverse("space_detail", args=[self.space.pk]))

        self.assertNotContains(response, "<script>alert(1)</script>")
        self.assertNotContains(response, "<img src=x onerror=alert(1)>")
        self.assertContains(response, "&lt;script&gt;alert(1)&lt;/script&gt;")
        self.assertContains(response, "&lt;img src=x onerror=alert(1)&gt;")
