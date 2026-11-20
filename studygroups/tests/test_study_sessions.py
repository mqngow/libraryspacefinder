from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from studygroups.models import StudyGroup, StudySession

User = get_user_model()


class StudySessionTests(TestCase):
    """Students can post, filter, and RSVP to course-specific study sessions."""

    @classmethod
    def setUpTestData(cls):
        cls.host = User.objects.create_user(username="riley", first_name="Riley")
        cls.peer = User.objects.create_user(username="jordan", first_name="Jordan")

    def _future_str(self, hours=24):
        dt = timezone.localtime(timezone.now() + timedelta(hours=hours))
        return dt.strftime("%Y-%m-%dT%H:%M")

    def test_post_standalone_session_and_auto_rsvp_host(self):
        self.client.force_login(self.host)
        response = self.client.post(
            reverse("study_session_create"),
            {
                "title": "Midterm Exam Review",
                "course_code": "econ2010",
                "course_name": "Principles of Microeconomics",
                "session_type": StudySession.SessionType.REVIEW,
                "starts_at": self._future_str(24),
                "ends_at": self._future_str(26),
                "location_note": "Shannon 3rd floor",
                "description": "Practice problems from chapters 1-5.",
            },
        )
        self.assertRedirects(response, reverse("study_group_list"))
        session = StudySession.objects.get()
        self.assertEqual(session.course_code, "ECON 2010")
        self.assertTrue(session.has_rsvp(self.host))

    def test_group_session_creation_and_permissions(self):
        group = StudyGroup.objects.create(
            name="CS 3240 Project Team",
            course_code="CS 3240",
            course_name="Software Engineering",
            creator=self.host,
        )
        group.add_member(self.host)

        # Non-member cannot post a session for the group
        self.client.force_login(self.peer)
        forbidden = self.client.post(
            reverse("group_session_create", args=[group.pk]),
            {
                "title": "Unauthorized Session",
                "session_type": StudySession.SessionType.PROJECT,
                "starts_at": self._future_str(12),
            },
        )
        self.assertEqual(forbidden.status_code, 403)
        self.assertEqual(StudySession.objects.count(), 0)

        # Member can post without re-entering course_code
        self.client.force_login(self.host)
        bad_end = self.client.post(
            reverse("group_session_create", args=[group.pk]),
            {
                "title": "Sprint Work",
                "session_type": StudySession.SessionType.PROJECT,
                "starts_at": self._future_str(24),
                "ends_at": self._future_str(22),
            },
        )
        self.assertEqual(bad_end.status_code, 200)
        self.assertContains(bad_end, "End time must be after start time.")

        ok = self.client.post(
            reverse("group_session_create", args=[group.pk]),
            {
                "title": "Sprint Work",
                "session_type": StudySession.SessionType.PROJECT,
                "starts_at": self._future_str(24),
                "ends_at": self._future_str(26),
            },
        )
        self.assertRedirects(ok, reverse("study_group_detail", args=[group.pk]))
        session = StudySession.objects.get()
        self.assertEqual(session.course_code, "CS 3240")
        self.assertEqual(session.group, group)

    def test_filter_upcoming_sessions_and_exclude_past(self):
        now = timezone.now()
        StudySession.objects.create(
            title="Past Review",
            course_code="CS 3240",
            session_type=StudySession.SessionType.REVIEW,
            starts_at=now - timedelta(hours=3),
            host=self.host,
        )
        StudySession.objects.create(
            title="CS Review",
            course_code="CS 3240",
            session_type=StudySession.SessionType.REVIEW,
            starts_at=now + timedelta(hours=5),
            host=self.host,
        )
        StudySession.objects.create(
            title="ECON Project",
            course_code="ECON 2010",
            session_type=StudySession.SessionType.PROJECT,
            starts_at=now + timedelta(hours=6),
            host=self.host,
        )

        all_upcoming = self.client.get(reverse("study_group_list"))
        self.assertNotContains(all_upcoming, "Past Review")
        self.assertContains(all_upcoming, "CS Review")
        self.assertContains(all_upcoming, "ECON Project")

        by_type = self.client.get(
            reverse("study_group_list"),
            {"session_type": StudySession.SessionType.PROJECT},
        )
        self.assertContains(by_type, "ECON Project")
        self.assertNotContains(by_type, "CS Review")

        by_course = self.client.get(
            reverse("study_group_list"),
            {"course": "CS 3240"},
        )
        self.assertContains(by_course, "CS Review")
        self.assertNotContains(by_course, "ECON Project")

    def test_rsvp_toggle_updates_schedule(self):
        session = StudySession.objects.create(
            title="Final Exam Cram",
            course_code="CS 3240",
            session_type=StudySession.SessionType.EXAM_PREP,
            starts_at=timezone.now() + timedelta(days=2),
            host=self.host,
        )

        self.client.force_login(self.peer)
        rsvp_on = self.client.post(
            reverse("study_session_rsvp", args=[session.pk]),
            {"next": reverse("study_group_list")},
            follow=True,
        )
        self.assertTrue(session.has_rsvp(self.peer))
        self.assertContains(rsvp_on, "Your Upcoming Schedule (RSVPs)")
        self.assertContains(rsvp_on, "Final Exam Cram")

        rsvp_off = self.client.post(
            reverse("study_session_rsvp", args=[session.pk]),
            {"next": reverse("study_group_list")},
            follow=True,
        )
        self.assertFalse(session.has_rsvp(self.peer))
        self.assertNotContains(rsvp_off, "Your Upcoming Schedule (RSVPs)")
