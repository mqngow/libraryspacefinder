
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from messaging.models import Conversation, ConversationReport

User = get_user_model()


class ConversationReportTests(TestCase):

    def setUp(self):
        self.user = User.objects.create_user(
            username="reporter",
            password="testpassword123",
        )
        self.other_user = User.objects.create_user(
            username="otheruser",
            password="testpassword123",
        )
        self.staff = User.objects.create_superuser(
            username="teststaff",
            email="staff@example.com",
            password="testpassword123",
        )

        self.public_conversation = Conversation.objects.create(
            title="Public Study Group",
            is_broadcast=True,
        )
        self.public_conversation.members.add(self.other_user)

        self.private_conversation = Conversation.objects.create(
            title="Private Study Group",
            is_broadcast=False,
        )
        self.private_conversation.members.add(self.other_user)

        self.report_url = reverse(
            "conversation_report",
            args=[self.public_conversation.pk],
        )

    def test_authenticated_user_can_report_public_conversation(self):
        self.client.force_login(self.user)

        response = self.client.post(
            self.report_url,
            {"reason": "This group contains spam."},
        )

        self.assertEqual(response.status_code, 302)
        self.assertEqual(ConversationReport.objects.count(), 1)

        report = ConversationReport.objects.get()

        self.assertEqual(report.reporter, self.user)
        self.assertEqual(report.conversation, self.public_conversation)
        self.assertEqual(report.reason, "This group contains spam.")
        self.assertEqual(
            report.status,
            ConversationReport.Status.OPEN,
        )

    def test_anonymous_user_cannot_report_conversation(self):
        response = self.client.post(
            self.report_url,
            {"reason": "Spam content."},
        )

        self.assertEqual(response.status_code, 302)
        self.assertEqual(ConversationReport.objects.count(), 0)

    def test_private_conversation_cannot_be_reported(self):
        self.client.force_login(self.user)

        private_url = reverse(
            "conversation_report",
            args=[self.private_conversation.pk],
        )

        response = self.client.post(
            private_url,
            {"reason": "This is spam."},
        )

        self.assertEqual(response.status_code, 404)
        self.assertEqual(ConversationReport.objects.count(), 0)

    def test_empty_reason_is_rejected(self):
        self.client.force_login(self.user)

        response = self.client.post(
            self.report_url,
            {"reason": "   "},
        )

        self.assertEqual(response.status_code, 400)
        self.assertEqual(ConversationReport.objects.count(), 0)

    def test_reason_over_2000_characters_is_rejected(self):
        self.client.force_login(self.user)

        response = self.client.post(
            self.report_url,
            {"reason": "a" * 2001},
        )

        self.assertEqual(response.status_code, 400)
        self.assertEqual(ConversationReport.objects.count(), 0)

    def test_get_request_cannot_submit_report(self):
        self.client.force_login(self.user)

        response = self.client.get(self.report_url)

        self.assertEqual(response.status_code, 405)
        self.assertEqual(ConversationReport.objects.count(), 0)

    def test_report_status_can_be_dismissed_and_resolved(self):
        report = ConversationReport.objects.create(
            conversation=self.public_conversation,
            reporter=self.user,
            reason="Spam study group.",
        )

        self.assertEqual(
            report.status,
            ConversationReport.Status.OPEN,
        )

        report.status = ConversationReport.Status.DISMISSED
        report.save()
        report.refresh_from_db()

        self.assertEqual(
            report.status,
            ConversationReport.Status.DISMISSED,
        )

        report.status = ConversationReport.Status.RESOLVED
        report.save()
        report.refresh_from_db()

        self.assertEqual(
            report.status,
            ConversationReport.Status.RESOLVED,
        )

    def test_regular_user_cannot_access_report_admin(self):
        self.client.force_login(self.user)

        response = self.client.get(
            reverse("admin:messaging_conversationreport_changelist")
        )

        self.assertNotEqual(response.status_code, 200)

    def test_admin_can_access_conversation_reports(self):
        self.client.force_login(self.staff)

        response = self.client.get(
            reverse("admin:messaging_conversationreport_changelist")
        )

        self.assertEqual(response.status_code, 200)

    def test_duplicate_pending_report_is_blocked_until_resolved(self):
        report_url = reverse("conversation_report", args=[self.public_conversation.pk])
        self.client.force_login(self.user)
        first = self.client.post(report_url, {"reason": "Spam link"}, follow=True)
        self.assertContains(first, "Your report has been submitted for administrator review.")
        self.assertEqual(ConversationReport.objects.count(), 1)

        # Another user (or same user) reporting again while OPEN is blocked without creating a duplicate.
        self.client.force_login(self.other_user)
        second = self.client.post(report_url, {"reason": "Duplicate spam report"}, follow=True)
        self.assertContains(second, "already been reported")
        self.assertEqual(ConversationReport.objects.count(), 1)

        # Once the open report is resolved, a new report can be filed later.
        ConversationReport.objects.update(status=ConversationReport.Status.RESOLVED)
        third = self.client.post(report_url, {"reason": "New issue appeared"}, follow=True)
        self.assertContains(third, "Your report has been submitted for administrator review.")
        self.assertEqual(ConversationReport.objects.count(), 2)
