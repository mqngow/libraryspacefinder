from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from spaces.models import Library, Space

User = get_user_model()


class SpaceClosureTests(TestCase):
    """Library managers can flag spaces and whole floors as closed."""

    @classmethod
    def setUpTestData(cls):
        cls.library = Library.objects.create(
            name="Closure Library",
            location="1 Closure Way",
        )
        cls.other_library = Library.objects.create(
            name="Open Library",
            location="2 Open Way",
        )
        cls.space = cls.make_space(cls.library, "Third Floor Room", "3")
        cls.same_floor = cls.make_space(cls.library, "Third Floor Tables", "3")
        cls.other_floor = cls.make_space(cls.library, "Fourth Floor Room", "4")
        cls.other_building = cls.make_space(cls.other_library, "Elsewhere Room", "3")
        cls.student = User.objects.create_user(username="riley")
        cls.manager = User.objects.create_user(username="morgan", is_staff=True)

    @staticmethod
    def make_space(library, name, floor):
        return Space.objects.create(
            library=library,
            name=name,
            space_type=Space.SpaceType.STUDY_ROOM,
            floor=floor,
            capacity=6,
        )

    def space_fields(self, **overrides):
        fields = {
            "library": self.library.pk,
            "name": "Third Floor Room",
            "space_type": Space.SpaceType.STUDY_ROOM,
            "floor": "3",
            "capacity": 6,
            "description": "",
        }
        fields.update(overrides)
        return fields

    def edit(self, **overrides):
        return self.client.post(
            reverse("space_edit", kwargs={"pk": self.space.pk}),
            self.space_fields(**overrides),
        )

    def close_floor(self, space, reason):
        return self.client.post(
            reverse("floor_closure", kwargs={"pk": space.pk}),
            {"closure_reason": reason},
        )

    def test_new_space_is_open(self):
        self.assertFalse(self.space.is_closed)
        self.assertEqual(self.space.closure_reason, "")

    def test_manager_can_close_a_space_with_a_reason(self):
        self.client.force_login(self.manager)

        response = self.edit(
            is_closed="on",
            closure_reason=Space.ClosureReason.MAINTENANCE,
        )

        self.assertRedirects(response, reverse("space_manage"))
        self.space.refresh_from_db()
        self.assertTrue(self.space.is_closed)
        self.assertEqual(self.space.closure_reason, Space.ClosureReason.MAINTENANCE)

    def test_closing_a_space_requires_a_reason(self):
        self.client.force_login(self.manager)

        response = self.edit(is_closed="on")

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Choose a reason for the closure.")
        self.space.refresh_from_db()
        self.assertFalse(self.space.is_closed)

    def test_reopening_a_space_clears_the_reason(self):
        Space.objects.filter(pk=self.space.pk).update(
            is_closed=True,
            closure_reason=Space.ClosureReason.PRIVATE_EVENT,
        )
        self.client.force_login(self.manager)

        self.edit(closure_reason=Space.ClosureReason.PRIVATE_EVENT)

        self.space.refresh_from_db()
        self.assertFalse(self.space.is_closed)
        self.assertEqual(self.space.closure_reason, "")

    def test_listing_shows_closed_spaces_with_the_reason(self):
        Space.objects.filter(pk=self.space.pk).update(
            is_closed=True,
            closure_reason=Space.ClosureReason.PRIVATE_EVENT,
        )

        closed = self.client.get(reverse("space_list"), {"q": "Third Floor Room"})
        still_open = self.client.get(reverse("space_list"), {"q": "Fourth Floor Room"})

        self.assertContains(closed, "Closed – Private event")
        self.assertNotContains(still_open, "Closed –")

    def test_manager_can_close_and_reopen_a_floor(self):
        self.client.force_login(self.manager)

        response = self.close_floor(self.space, Space.ClosureReason.MAINTENANCE)

        self.assertRedirects(response, reverse("space_manage"))
        for space in (self.space, self.same_floor):
            space.refresh_from_db()
            self.assertTrue(space.is_closed)
            self.assertEqual(space.closure_reason, Space.ClosureReason.MAINTENANCE)
        for space in (self.other_floor, self.other_building):
            space.refresh_from_db()
            self.assertFalse(space.is_closed)

        self.close_floor(self.same_floor, "")

        for space in (self.space, self.same_floor):
            space.refresh_from_db()
            self.assertFalse(space.is_closed)
            self.assertEqual(space.closure_reason, "")

    def test_floor_closure_rejects_an_unknown_reason(self):
        self.client.force_login(self.manager)

        response = self.close_floor(self.space, "holiday")

        self.assertEqual(response.status_code, 400)
        self.space.refresh_from_db()
        self.assertFalse(self.space.is_closed)

    def test_floor_closure_must_be_posted(self):
        self.client.force_login(self.manager)

        response = self.client.get(
            reverse("floor_closure", kwargs={"pk": self.space.pk})
        )

        self.assertEqual(response.status_code, 405)

    def test_student_cannot_close_a_floor(self):
        self.client.force_login(self.student)

        response = self.close_floor(self.space, Space.ClosureReason.MAINTENANCE)

        self.assertEqual(response.status_code, 403)
        self.space.refresh_from_db()
        self.assertFalse(self.space.is_closed)

    def test_manage_page_confirmation_closed_pill_and_flash_feedback(self):
        self.client.force_login(self.manager)
        manage_page = self.client.get(reverse("space_manage"))
        self.assertContains(manage_page, "Close all spaces on this floor?")

        closed = self.client.post(
            reverse("floor_closure", kwargs={"pk": self.space.pk}),
            {"closure_reason": Space.ClosureReason.MAINTENANCE},
            follow=True,
        )
        self.assertContains(closed, "Closed 2 space(s)")
        self.assertContains(closed, 'class="status-closed"')

        reopened = self.client.post(
            reverse("floor_closure", kwargs={"pk": self.space.pk}),
            {"closure_reason": ""},
            follow=True,
        )
        self.assertContains(reopened, "Reopened 2 space(s)")
