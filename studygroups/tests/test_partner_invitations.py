from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from messaging.models import Conversation, DirectMessage
from studygroups.models import (
    StudyGroup,
    StudyInvitation,
    StudyPartnerListing,
    StudySession,
)

User = get_user_model()


class StudyPartnerAndInvitationTests(TestCase):
    """Students can list courses, find classmates by course code, send invitations, and respond."""

    @classmethod
    def setUpTestData(cls):
        cls.riley = User.objects.create_user(
            username="riley", email="riley@virginia.edu", first_name="Riley"
        )
        cls.jordan = User.objects.create_user(
            username="jordan", email="jordan@virginia.edu", first_name="Jordan"
        )
        cls.sam = User.objects.create_user(
            username="sam", email="sam@virginia.edu", first_name="Sam"
        )

    def _future_str(self, hours=24):
        dt = timezone.localtime(timezone.now() + timedelta(hours=hours))
        return dt.strftime("%Y-%m-%dT%H:%M")

    def test_add_and_search_study_partner_listing_by_course_code(self):
        self.client.force_login(self.jordan)
        resp = self.client.post(
            reverse("partner_listing_save"),
            {
                "course_code": "econ 2010",
                "course_name": "Microeconomics",
                "focus": "Microeconomics psets",
            },
        )
        self.assertRedirects(resp, reverse("study_group_list"))
        listing = StudyPartnerListing.objects.get(user=self.jordan)
        self.assertEqual(listing.course_code, "ECON 2010")

        self.client.force_login(self.riley)
        found = self.client.get(reverse("study_group_list"), {"course": "econ2010"})
        self.assertContains(found, "Jordan")
        self.assertContains(found, "Microeconomics psets")

        other = self.client.get(reverse("study_group_list"), {"course": "CS 3240"})
        self.assertNotContains(other, "Microeconomics psets")

    def test_manual_invitation_creates_private_dm_thread(self):
        StudyPartnerListing.objects.create(
            user=self.jordan, course_code="CS 3240", focus="Exam prep"
        )

        self.client.force_login(self.riley)
        resp = self.client.post(
            reverse("study_invitation_send"),
            {
                "recipient_id": self.jordan.pk,
                "course_code": "cs3240",
                "message": "Want to meet at Clemons tomorrow at 5?",
            },
        )
        self.assertRedirects(resp, reverse("study_group_list"))

        inv = StudyInvitation.objects.get()
        self.assertEqual(inv.sender, self.riley)
        self.assertEqual(inv.recipient, self.jordan)
        self.assertEqual(inv.course_code, "CS 3240")
        self.assertIsNotNone(inv.conversation)
        self.assertTrue(inv.conversation.is_member(self.riley))
        self.assertTrue(inv.conversation.is_member(self.jordan))
        self.assertFalse(inv.conversation.is_member(self.sam))
        self.assertTrue(
            DirectMessage.objects.filter(
                conversation=inv.conversation,
                body__icontains="Want to meet at Clemons tomorrow at 5?",
            ).exists()
        )

        # Outsider cannot view the invitation DM
        self.client.force_login(self.sam)
        self.assertEqual(
            self.client.get(
                reverse("conversation_detail", args=[inv.conversation.pk])
            ).status_code,
            403,
        )

    def test_scheduling_session_auto_invites_matching_course_peers(self):
        StudyPartnerListing.objects.create(
            user=self.jordan, course_code="CS 3240", focus="Exam prep"
        )
        StudyPartnerListing.objects.create(
            user=self.sam, course_code="ECON 2010", focus="Problem sets"
        )
        StudyPartnerListing.objects.create(
            user=self.riley, course_code="CS 3240", focus="Self listing"
        )

        self.client.force_login(self.riley)
        resp = self.client.post(
            reverse("study_session_create"),
            {
                "title": "CS 3240 Final Review",
                "course_code": "cs3240",
                "session_type": StudySession.SessionType.REVIEW,
                "starts_at": self._future_str(30),
                "location_note": "Brown 148",
                "invite_peers": "on",
            },
            follow=True,
        )
        self.assertContains(resp, "invited 1 classmate(s)")
        self.assertEqual(StudyInvitation.objects.count(), 1)
        inv = StudyInvitation.objects.get()
        self.assertEqual(inv.recipient, self.jordan)
        self.assertEqual(inv.session.title, "CS 3240 Final Review")
        self.assertFalse(
            StudyInvitation.objects.filter(recipient=self.sam).exists()
        )
        self.assertFalse(
            StudyInvitation.objects.filter(recipient=self.riley).exists()
        )

    def test_accept_and_decline_invitation_permissions_and_membership(self):
        group = StudyGroup.objects.create(
            name="CS 3240 Crew", course_code="CS 3240", creator=self.riley
        )
        group.ensure_conversation()
        group.add_member(self.riley)
        session = StudySession.objects.create(
            group=group,
            title="Team Sync",
            course_code="CS 3240",
            starts_at=timezone.now() + timedelta(days=1),
            host=self.riley,
        )
        inv = StudyInvitation.objects.create(
            sender=self.riley,
            recipient=self.jordan,
            course_code="CS 3240",
            group=group,
            session=session,
        )

        # Outsider cannot respond to someone else's invitation
        self.client.force_login(self.sam)
        self.assertEqual(
            self.client.post(
                reverse("study_invitation_respond", args=[inv.pk]),
                {"action": "accept"},
            ).status_code,
            403,
        )

        # Recipient accepts: joins group, chat, and session RSVP
        self.client.force_login(self.jordan)
        resp = self.client.post(
            reverse("study_invitation_respond", args=[inv.pk]),
            {"action": "accept"},
        )
        self.assertRedirects(resp, reverse("study_group_list"))
        inv.refresh_from_db()
        self.assertEqual(inv.status, StudyInvitation.Status.ACCEPTED)
        self.assertTrue(group.is_member(self.jordan))
        self.assertTrue(group.conversation.is_member(self.jordan))
        self.assertTrue(session.has_rsvp(self.jordan))

        # Decline flow
        inv2 = StudyInvitation.objects.create(
            sender=self.riley, recipient=self.sam, course_code="CS 3240"
        )
        self.client.force_login(self.sam)
        self.client.post(
            reverse("study_invitation_respond", args=[inv2.pk]),
            {"action": "decline"},
        )
        inv2.refresh_from_db()
        self.assertEqual(inv2.status, StudyInvitation.Status.DECLINED)

    def test_remove_partner_listing_requires_ownership(self):
        listing = StudyPartnerListing.objects.create(
            user=self.jordan, course_code="CS 3240"
        )
        self.client.force_login(self.riley)
        self.assertEqual(
            self.client.post(
                reverse("partner_listing_remove", args=[listing.pk])
            ).status_code,
            403,
        )
        self.assertTrue(StudyPartnerListing.objects.filter(pk=listing.pk).exists())

        self.client.force_login(self.jordan)
        self.client.post(reverse("partner_listing_remove", args=[listing.pk]))
        self.assertFalse(StudyPartnerListing.objects.filter(pk=listing.pk).exists())
