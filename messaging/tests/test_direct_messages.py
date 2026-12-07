from datetime import datetime, timezone as dt_timezone

from django.conf import settings
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from messaging.models import Conversation, DirectMessage

User = get_user_model()


class DirectMessagingTests(TestCase):
    """Any user (including admins) can send private messages and add members to conversations."""

    @classmethod
    def setUpTestData(cls):
        cls.student = User.objects.create_user(
            username="riley", email="riley@virginia.edu", first_name="Riley"
        )
        cls.partner = User.objects.create_user(
            username="jordan", email="jordan@virginia.edu", first_name="Jordan"
        )
        cls.outsider = User.objects.create_user(
            username="sam", email="sam@virginia.edu", first_name="Sam"
        )
        cls.admin = User.objects.create_user(
            username="morgan",
            email="morgan@virginia.edu",
            first_name="Morgan",
            is_staff=True,
        )

    def test_anonymous_visitor_cannot_access_messages(self):
        response = self.client.get(reverse("inbox"))
        self.assertEqual(response.status_code, 302)

    def test_start_conversation_and_send_messages(self):
        self.client.force_login(self.student)
        response = self.client.post(
            reverse("conversation_start"),
            {
                "recipient": "jordan",
                "title": "CS 3240 Study Session",
                "body": "Want to meet at Clemons at 4pm?",
            },
        )
        conv = Conversation.objects.get()
        self.assertRedirects(response, reverse("conversation_detail", args=[conv.pk]))
        self.assertEqual(conv.title, "CS 3240 Study Session")
        self.assertCountEqual(conv.members.all(), [self.student, self.partner])

        self.client.force_login(self.partner)
        reply = self.client.post(
            reverse("conversation_send", args=[conv.pk]),
            {"body": "Sounds good, see you on Floor 2!"},
        )
        self.assertRedirects(reply, reverse("conversation_detail", args=[conv.pk]))
        self.assertEqual(conv.messages.count(), 2)

        page = self.client.get(reverse("conversation_detail", args=[conv.pk]))
        self.assertContains(page, "Want to meet at Clemons at 4pm?")
        self.assertContains(page, "Sounds good, see you on Floor 2!")

    def test_non_members_cannot_view_or_post_in_conversation(self):
        conv = Conversation.objects.create(title="Private Chat")
        conv.members.add(self.student, self.partner)
        DirectMessage.objects.create(
            conversation=conv, sender=self.student, body="Secret message."
        )

        self.client.force_login(self.outsider)
        inbox = self.client.get(reverse("inbox"))
        self.assertNotContains(inbox, "Private Chat")

        detail = self.client.get(reverse("conversation_detail", args=[conv.pk]))
        self.assertEqual(detail.status_code, 403)

        send = self.client.post(
            reverse("conversation_send", args=[conv.pk]),
            {"body": "Trying to snoop."},
        )
        self.assertEqual(send.status_code, 403)
        self.assertEqual(conv.messages.count(), 1)

        add = self.client.post(
            reverse("conversation_add_member", args=[conv.pk]),
            {"member": "sam"},
        )
        self.assertEqual(add.status_code, 403)
        self.assertFalse(conv.is_member(self.outsider))

    def test_admin_can_privately_message_participant(self):
        self.client.force_login(self.admin)
        self.client.post(
            reverse("conversation_start"),
            {
                "recipient": "riley@virginia.edu",
                "title": "Report follow-up",
                "body": "Could you share more details about the issue?",
            },
        )
        conv = Conversation.objects.get()
        self.assertCountEqual(conv.members.all(), [self.admin, self.student])

        self.client.force_login(self.outsider)
        self.assertEqual(
            self.client.get(reverse("conversation_detail", args=[conv.pk])).status_code,
            403,
        )

        self.client.force_login(self.student)
        page = self.client.get(reverse("conversation_detail", args=[conv.pk]))
        self.assertEqual(page.status_code, 200)
        self.assertContains(page, "Could you share more details about the issue?")

    def test_member_can_add_new_member_to_existing_conversation(self):
        conv = Conversation.objects.create(title="Group Study")
        conv.members.add(self.student, self.partner)

        self.client.force_login(self.student)
        response = self.client.post(
            reverse("conversation_add_member", args=[conv.pk]),
            {"member": "sam"},
        )
        self.assertRedirects(response, reverse("conversation_detail", args=[conv.pk]))
        self.assertTrue(conv.is_member(self.outsider))

        self.client.force_login(self.outsider)
        page = self.client.get(reverse("conversation_detail", args=[conv.pk]))
        self.assertEqual(page.status_code, 200)
        self.assertContains(page, "Group Study")


class BroadcastAndGroupConversationTests(TestCase):
    """Announcements and group conversations open to all signed-in users."""

    @classmethod
    def setUpTestData(cls):
        cls.student = User.objects.create_user(username="riley", first_name="Riley")
        cls.other_user = User.objects.create_user(username="sam", first_name="Sam")
        cls.admin = User.objects.create_user(
            username="morgan", first_name="Morgan", is_staff=True
        )

    def test_broadcast_conversation_is_visible_and_open_to_all_users(self):
        self.client.force_login(self.admin)
        response = self.client.post(
            reverse("broadcast_start"),
            {
                "title": "Finals Study Group Finder",
                "body": "Post here to find study partners for finals week!",
            },
        )
        conv = Conversation.objects.get()
        self.assertTrue(conv.is_broadcast)
        self.assertRedirects(response, reverse("conversation_detail", args=[conv.pk]))

        # Any other user who was not explicitly added can see it in their inbox and reply
        self.client.force_login(self.other_user)
        inbox = self.client.get(reverse("inbox"))
        self.assertContains(inbox, "Finals Study Group Finder")

        detail = self.client.get(reverse("conversation_detail", args=[conv.pk]))
        self.assertEqual(detail.status_code, 200)
        self.assertContains(
            detail, "Post here to find study partners for finals week!"
        )

        reply = self.client.post(
            reverse("conversation_send", args=[conv.pk]),
            {"body": "Anyone studying for CS 3240 at Shannon?"},
        )
        self.assertRedirects(reply, reverse("conversation_detail", args=[conv.pk]))
        self.assertEqual(conv.messages.count(), 2)

    def test_message_timestamps_render_in_eastern_time(self):
        self.assertEqual(settings.TIME_ZONE, "America/New_York")
        self.client.force_login(self.admin)
        conv = Conversation.objects.create(is_broadcast=True, title="Timezone Check")
        msg = DirectMessage.objects.create(
            conversation=conv,
            sender=self.admin,
            body="Afternoon check-in",
        )
        # 19:15 UTC corresponds to 3:15 p.m. EDT (America/New_York) in July.
        DirectMessage.objects.filter(pk=msg.pk).update(
            created_at=datetime(2026, 7, 15, 19, 15, tzinfo=dt_timezone.utc)
        )
        detail = self.client.get(reverse("conversation_detail", args=[conv.pk]))
        self.assertContains(detail, "3:15 p.m.")
        self.assertNotContains(detail, "7:15 p.m.")

    def test_member_and_sender_labels_include_username(self):
        first_jordan = User.objects.create_user(
            username="jordan", email="jordan@virginia.edu", first_name="Jordan"
        )
        duplicate_jordan = User.objects.create_user(
            username="jordan2", email="jordan2@virginia.edu", first_name="Jordan"
        )
        conv = Conversation.objects.create()
        conv.members.add(self.admin, first_jordan, duplicate_jordan)
        DirectMessage.objects.create(
            conversation=conv,
            sender=first_jordan,
            body="Which Jordan are you looking for?",
        )

        self.client.force_login(self.admin)
        inbox = self.client.get(reverse("inbox"))
        self.assertContains(inbox, "Jordan (@jordan)")
        self.assertContains(inbox, "Jordan (@jordan2)")

        detail = self.client.get(reverse("conversation_detail", args=[conv.pk]))
        self.assertContains(detail, "Jordan (@jordan)")
        self.assertContains(detail, "Jordan (@jordan2)")

    def test_direct_messages_are_encrypted_at_rest_with_aes256_gcm(self):
        from django.db import connection
        from django.test import override_settings
        from messaging.encryption import ENCRYPTED_PREFIX, decrypt_text

        conv = Conversation.objects.create(title="Encrypted Chat")
        conv.members.add(self.admin, self.other_user)
        secret_text = "Confidential CS 3240 meeting code: 9842"
        msg_one = DirectMessage.objects.create(
            conversation=conv, sender=self.admin, body=secret_text
        )
        msg_two = DirectMessage.objects.create(
            conversation=conv, sender=self.other_user, body=secret_text
        )

        # Raw database rows store authenticated ciphertext with unique nonces, never plaintext.
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT body FROM messaging_directmessage WHERE id IN (%s, %s) ORDER BY id",
                [msg_one.pk, msg_two.pk],
            )
            raw_one, raw_two = [row[0] for row in cursor.fetchall()]

        self.assertTrue(raw_one.startswith(ENCRYPTED_PREFIX))
        self.assertTrue(raw_two.startswith(ENCRYPTED_PREFIX))
        self.assertNotIn(secret_text, raw_one)
        self.assertNotEqual(raw_one, raw_two)

        # ORM and view automatically decrypt the stored ciphertext.
        self.assertEqual(DirectMessage.objects.get(pk=msg_one.pk).body, secret_text)
        self.client.force_login(self.admin)
        detail = self.client.get(reverse("conversation_detail", args=[conv.pk]))
        self.assertContains(detail, secret_text)

        # Tampering with ciphertext fails authentication cleanly.
        tampered = raw_one[:-4] + ("AAAA" if not raw_one.endswith("AAAA") else "BBBB")
        with self.assertRaises(ValueError):
            decrypt_text(tampered)

        # Legacy unencrypted rows remain readable without error.
        with connection.cursor() as cursor:
            cursor.execute(
                "UPDATE messaging_directmessage SET body = %s WHERE id = %s",
                ["Legacy plaintext message", msg_two.pk],
            )
        self.assertEqual(
            DirectMessage.objects.get(pk=msg_two.pk).body,
            "Legacy plaintext message",
        )

        # Switching to MESSAGE_ENCRYPTION_KEY still decrypts messages encrypted under SECRET_KEY.
        with override_settings(MESSAGE_ENCRYPTION_KEY="dedicated-message-key"):
            self.assertEqual(DirectMessage.objects.get(pk=msg_one.pk).body, secret_text)
            rotated = DirectMessage.objects.create(
                conversation=conv, sender=self.admin, body="Under dedicated key"
            )
            self.assertEqual(
                DirectMessage.objects.get(pk=rotated.pk).body,
                "Under dedicated key",
            )
