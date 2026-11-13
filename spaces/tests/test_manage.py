from django.conf import settings
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from spaces.models import Library, Space

User = get_user_model()


class ManageSpacesTests(TestCase):
    """Only library managers (staff) can add, edit, and delete spaces."""

    @classmethod
    def setUpTestData(cls):
        cls.library = Library.objects.create(
            name="Managed Library",
            location="1 Manager Way",
        )
        cls.space = Space.objects.create(
            library=cls.library,
            name="Managed Room",
            space_type=Space.SpaceType.STUDY_ROOM,
            floor="3",
            capacity=6,
            description="Starts on the list.",
        )
        cls.student = User.objects.create_user(username="riley")
        cls.manager = User.objects.create_user(username="morgan", is_staff=True)
        cls.superuser = User.objects.create_superuser(username="casey")

    def space_fields(self, **overrides):
        fields = {
            "library": self.library.pk,
            "name": "Added Room",
            "space_type": Space.SpaceType.OPEN_SEATING,
            "floor": "1",
            "capacity": 10,
            "description": "Tables by the entrance.",
        }
        fields.update(overrides)
        return fields

    def test_anonymous_visitor_is_sent_to_login(self):
        for name, kwargs in (
            ("space_manage", {}),
            ("space_create", {}),
            ("space_edit", {"pk": self.space.pk}),
            ("space_delete", {"pk": self.space.pk}),
        ):
            url = reverse(name, kwargs=kwargs)
            response = self.client.get(url)
            self.assertRedirects(response, f"{settings.LOGIN_URL}?next={url}")

    def test_student_cannot_manage_spaces(self):
        self.client.force_login(self.student)

        for name, kwargs in (
            ("space_manage", {}),
            ("space_create", {}),
            ("space_edit", {"pk": self.space.pk}),
            ("space_delete", {"pk": self.space.pk}),
        ):
            response = self.client.get(reverse(name, kwargs=kwargs))
            self.assertEqual(response.status_code, 403)
            self.assertContains(response, "Only library managers can manage spaces.", status_code=403)

        response = self.client.post(reverse("space_create"), self.space_fields())
        self.assertEqual(response.status_code, 403)
        self.assertFalse(Space.objects.filter(name="Added Room").exists())

    def test_manager_can_open_the_manage_page(self):
        self.client.force_login(self.manager)

        response = self.client.get(reverse("space_manage"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Managed Room")
        self.assertContains(response, "Managed Library")
        self.assertContains(response, "1 Manager Way")
        self.assertContains(response, reverse("space_create"))

    def test_superuser_can_open_the_manage_page(self):
        self.client.force_login(self.superuser)

        response = self.client.get(reverse("space_manage"))

        self.assertEqual(response.status_code, 200)

    def test_manager_can_open_the_add_and_edit_forms(self):
        self.client.force_login(self.manager)

        add = self.client.get(reverse("space_create"))
        edit = self.client.get(reverse("space_edit", kwargs={"pk": self.space.pk}))

        self.assertContains(add, "Add a space")
        self.assertEqual(edit.status_code, 200)
        self.assertContains(edit, 'value="Managed Room"')

    def test_manager_can_add_a_space(self):
        self.client.force_login(self.manager)

        response = self.client.post(reverse("space_create"), self.space_fields())

        self.assertRedirects(response, reverse("space_manage"))
        space = Space.objects.get(name="Added Room")
        self.assertEqual(space.library, self.library)
        self.assertEqual(space.capacity, 10)

        listing = self.client.get(reverse("space_list"), {"q": "Added Room"})
        self.assertContains(listing, "Added Room")
        self.assertContains(listing, "Tables by the entrance.")

    def test_invalid_space_is_not_saved(self):
        self.client.force_login(self.manager)

        response = self.client.post(
            reverse("space_create"),
            self.space_fields(name="", capacity=0),
        )

        self.assertEqual(response.status_code, 200)
        self.assertFalse(Space.objects.filter(name="").exists())
        self.assertContains(response, "This field is required.")

    def test_manager_can_edit_a_space(self):
        self.client.force_login(self.manager)

        response = self.client.post(
            reverse("space_edit", kwargs={"pk": self.space.pk}),
            self.space_fields(name="Renamed Room", capacity=8),
        )

        self.assertRedirects(response, reverse("space_manage"))
        self.space.refresh_from_db()
        self.assertEqual(self.space.name, "Renamed Room")
        self.assertEqual(self.space.capacity, 8)

    def test_get_delete_does_not_remove_the_space(self):
        self.client.force_login(self.manager)

        response = self.client.get(
            reverse("space_delete", kwargs={"pk": self.space.pk})
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Delete Managed Room?")
        self.assertTrue(Space.objects.filter(pk=self.space.pk).exists())

    def test_manager_can_delete_a_space(self):
        self.client.force_login(self.manager)

        response = self.client.post(
            reverse("space_delete", kwargs={"pk": self.space.pk})
        )

        self.assertRedirects(response, reverse("space_manage"))
        self.assertFalse(Space.objects.filter(pk=self.space.pk).exists())

    def test_student_cannot_delete_a_space(self):
        self.client.force_login(self.student)

        response = self.client.post(
            reverse("space_delete", kwargs={"pk": self.space.pk})
        )

        self.assertEqual(response.status_code, 403)
        self.assertTrue(Space.objects.filter(pk=self.space.pk).exists())

    def test_missing_space_is_a_404_for_a_manager(self):
        self.client.force_login(self.manager)

        response = self.client.get(reverse("space_edit", kwargs={"pk": 999999}))

        self.assertEqual(response.status_code, 404)
