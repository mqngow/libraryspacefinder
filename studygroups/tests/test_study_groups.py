from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from studygroups.models import StudyGroup

User = get_user_model()


class StudyGroupTests(TestCase):
    """Students can create, search by course code, join, and leave study groups."""

    @classmethod
    def setUpTestData(cls):
        cls.creator = User.objects.create_user(
            username="riley", email="riley@virginia.edu", first_name="Riley"
        )
        cls.classmate = User.objects.create_user(
            username="jordan", email="jordan@virginia.edu", first_name="Jordan"
        )

    def test_anonymous_can_browse_but_cannot_create_or_join(self):
        group = StudyGroup.objects.create(
            name="Midterm Prep",
            course_code="CS 3240",
            creator=self.creator,
        )

        listing = self.client.get(reverse("study_group_list"))
        self.assertEqual(listing.status_code, 200)
        self.assertContains(listing, "Midterm Prep")

        self.assertEqual(
            self.client.post(
                reverse("study_group_create"),
                {"name": "Anon Group", "course_code": "CS 3240"},
            ).status_code,
            302,
        )
        self.assertEqual(
            self.client.post(reverse("study_group_join", args=[group.pk])).status_code,
            302,
        )
        self.assertEqual(
            self.client.post(reverse("study_group_leave", args=[group.pk])).status_code,
            302,
        )

    def test_create_group_normalizes_course_code_and_creates_chat(self):
        self.client.force_login(self.creator)
        response = self.client.post(
            reverse("study_group_create"),
            {
                "name": "Sprint Planning Crew",
                "course_code": "  cs3240 ",
                "course_name": "Software Engineering",
                "description": "Preparing for the exam.",
            },
        )
        group = StudyGroup.objects.get()
        self.assertRedirects(response, reverse("study_group_detail", args=[group.pk]))
        self.assertEqual(group.course_code, "CS 3240")
        self.assertTrue(group.is_member(self.creator))
        self.assertIsNotNone(group.conversation)
        self.assertTrue(group.conversation.is_member(self.creator))

    def test_search_filters_by_course_code_and_course_name(self):
        StudyGroup.objects.create(
            name="Algorithms Crew",
            course_code="CS 3240",
            course_name="Software Engineering",
            creator=self.creator,
        )
        StudyGroup.objects.create(
            name="Microeconomics Review",
            course_code="ECON 2010",
            course_name="Principles of Microeconomics",
            creator=self.creator,
        )

        by_code = self.client.get(reverse("study_group_list"), {"course": "cs3240"})
        self.assertContains(by_code, "Algorithms Crew")
        self.assertNotContains(by_code, "Microeconomics Review")

        by_name = self.client.get(
            reverse("study_group_list"), {"course": "Microeconomics"}
        )
        self.assertContains(by_name, "Microeconomics Review")
        self.assertNotContains(by_name, "Algorithms Crew")

    def test_join_and_leave_sync_group_chat_membership(self):
        group = StudyGroup.objects.create(
            name="Project Group",
            course_code="CS 3240",
            creator=self.creator,
        )
        group.ensure_conversation()
        group.add_member(self.creator)

        self.client.force_login(self.classmate)
        chat_url = reverse("conversation_detail", args=[group.conversation.pk])
        self.assertEqual(self.client.get(chat_url).status_code, 403)

        join_resp = self.client.post(reverse("study_group_join", args=[group.pk]))
        self.assertRedirects(join_resp, reverse("study_group_detail", args=[group.pk]))
        self.assertTrue(group.is_member(self.classmate))
        self.assertEqual(self.client.get(chat_url).status_code, 200)

        leave_resp = self.client.post(reverse("study_group_leave", args=[group.pk]))
        self.assertRedirects(leave_resp, reverse("study_group_list"))
        self.assertFalse(group.is_member(self.classmate))
        self.assertEqual(self.client.get(chat_url).status_code, 403)

    def test_escapes_group_name_and_description(self):
        StudyGroup.objects.create(
            name="<script>alert(1)</script>",
            course_code="CS 3240",
            description="<img src=x onerror=alert(1)>",
            creator=self.creator,
        )
        response = self.client.get(reverse("study_group_list"))
        self.assertNotContains(response, "<script>alert(1)</script>")
        self.assertNotContains(response, "<img src=x onerror=alert(1)>")
        self.assertContains(response, "&lt;script&gt;alert(1)&lt;/script&gt;")
        self.assertContains(response, "&lt;img src=x onerror=alert(1)&gt;")

    def test_tabbed_layout_and_tab_query_param(self):
        response = self.client.get(reverse("study_group_list"), {"tab": "sessions"})
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'role="tablist"')
        self.assertContains(
            response,
            'data-tab="sessions"',
        )
        self.assertContains(
            response,
            '<div id="tab-sessions" role="tabpanel" class="tab-panel active">',
        )

    def test_invalid_group_create_reopens_modal(self):
        self.client.force_login(self.creator)
        response = self.client.post(
            reverse("study_group_create"),
            {"name": "   ", "course_code": "CS 3240"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(
            response,
            '<div id="modal-create-group" class="modal-backdrop open"',
        )

    def test_duplicate_study_group_is_rejected_case_insensitively(self):
        StudyGroup.objects.create(
            name="Midterm Prep",
            course_code="CS 3240",
            creator=self.creator,
        )
        self.client.force_login(self.classmate)
        response = self.client.post(
            reverse("study_group_create"),
            {"name": "midterm prep", "course_code": "cs3240"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(StudyGroup.objects.count(), 1)
        self.assertContains(response, "already exists")
        self.assertContains(
            response,
            '<div id="modal-create-group" class="modal-backdrop open"',
        )

    def test_creator_and_staff_can_edit_and_delete_group_while_non_creators_forbidden(self):
        group = StudyGroup.objects.create(
            name="Finals Review",
            course_code="CS 3240",
            creator=self.creator,
        )
        staff = User.objects.create_user(
            username="librarian", email="lib@virginia.edu", is_staff=True
        )

        # Non-creator classmate cannot see manage buttons or POST to edit/delete.
        self.client.force_login(self.classmate)
        detail = self.client.get(reverse("study_group_detail", args=[group.pk]))
        self.assertNotContains(detail, "Edit group")
        self.assertNotContains(detail, "Delete group")
        self.assertEqual(
            self.client.post(
                reverse("study_group_edit", args=[group.pk]),
                {"name": "Hijacked", "course_code": "CS 3240"},
            ).status_code,
            403,
        )
        self.assertEqual(
            self.client.post(reverse("study_group_delete", args=[group.pk])).status_code,
            403,
        )

        # Creator can edit the group.
        self.client.force_login(self.creator)
        creator_detail = self.client.get(reverse("study_group_detail", args=[group.pk]))
        self.assertContains(creator_detail, "Edit group")
        self.assertContains(creator_detail, "Delete group")
        edit_resp = self.client.post(
            reverse("study_group_edit", args=[group.pk]),
            {
                "name": "Finals Review Updated",
                "course_code": "CS 3240",
                "course_name": "Software Engineering",
                "description": "Updated focus areas.",
            },
            follow=True,
        )
        self.assertRedirects(edit_resp, reverse("study_group_detail", args=[group.pk]))
        group.refresh_from_db()
        self.assertEqual(group.name, "Finals Review Updated")

        # Staff can delete the group cleanly.
        self.client.force_login(staff)
        del_resp = self.client.post(
            reverse("study_group_delete", args=[group.pk]), follow=True
        )
        self.assertRedirects(del_resp, reverse("study_group_list"))
        self.assertFalse(StudyGroup.objects.filter(pk=group.pk).exists())
        self.assertContains(del_resp, "Deleted study group Finals Review Updated.")

    def test_silent_working_tag_creation_filtering_and_sessions(self):
        from datetime import timedelta
        from django.utils import timezone
        from studygroups.models import StudySession

        self.client.force_login(self.creator)
        create_resp = self.client.post(
            reverse("study_group_create"),
            {
                "name": "Pomodoro Silent Pod",
                "course_code": "CS 3240",
                "description": "Heads-down accountability.",
                "is_silent_working": "on",
            },
            follow=True,
        )
        silent_group = StudyGroup.objects.get(name="Pomodoro Silent Pod")
        self.assertTrue(silent_group.is_silent_working)
        self.assertContains(create_resp, "Silent working / Accountability")

        regular_group = StudyGroup.objects.create(
            name="Regular Discussion",
            course_code="CS 3240",
            creator=self.classmate,
            is_silent_working=False,
        )

        # Upcoming sessions: one silent_work, one general.
        starts = timezone.now() + timedelta(days=1)
        StudySession.objects.create(
            title="2hr Silent Accountability Block",
            course_code="CS 3240",
            session_type=StudySession.SessionType.SILENT_WORK,
            starts_at=starts,
            host=self.creator,
        )
        StudySession.objects.create(
            title="Open Q&A Discussion",
            course_code="CS 3240",
            session_type=StudySession.SessionType.GENERAL,
            starts_at=starts,
            host=self.classmate,
        )

        filtered_groups = self.client.get(reverse("study_group_list"), {"silent": "1"})
        self.assertContains(filtered_groups, "Pomodoro Silent Pod")
        self.assertContains(filtered_groups, "Silent working / Accountability")
        self.assertNotContains(filtered_groups, regular_group.name)

        filtered_sessions = self.client.get(
            reverse("study_group_list"), {"silent": "1", "tab": "sessions"}
        )
        self.assertContains(filtered_sessions, "2hr Silent Accountability Block")
        self.assertNotContains(filtered_sessions, "Open Q&A Discussion")
