from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from spaces.models import Library, Space

User = get_user_model()


class AmenityFilterTests(TestCase):
    """Students can narrow the space list by amenities (#6)."""

    @classmethod
    def setUpTestData(cls):
        library = Library.objects.create(name="Amenity Library", location="1 Amenity Way")
        cls.outlets_only = cls.make_space(library, "Outlet Corner", has_outlets=True)
        cls.outlets_and_quiet = cls.make_space(
            library, "Quiet Outlet Room", has_outlets=True, is_quiet=True
        )
        cls.plain = cls.make_space(library, "Plain Table")

    @staticmethod
    def make_space(library, name, **amenities):
        return Space.objects.create(
            library=library,
            name=name,
            space_type=Space.SpaceType.OPEN_SEATING,
            floor="1",
            capacity=8,
            **amenities,
        )

    def listed_names(self, params):
        response = self.client.get(reverse("space_list"), params)
        return {space.name for space in response.context["spaces"]}

    def test_one_amenity_filter(self):
        names = self.listed_names({"amenity": ["has_outlets"]})
        self.assertIn("Outlet Corner", names)
        self.assertIn("Quiet Outlet Room", names)
        self.assertNotIn("Plain Table", names)

    def test_multiple_amenities_must_all_match(self):
        names = self.listed_names({"amenity": ["has_outlets", "is_quiet"]})
        self.assertIn("Quiet Outlet Room", names)
        self.assertNotIn("Outlet Corner", names)

    def test_unknown_amenity_is_ignored(self):
        names = self.listed_names({"amenity": ["capacity"]})
        self.assertIn("Plain Table", names)

    def test_cards_show_amenities(self):
        response = self.client.get(reverse("space_list"), {"q": "Quiet Outlet Room"})
        self.assertContains(response, "<li>Outlets</li>", html=True)
        self.assertContains(response, "<li>Quiet zone</li>", html=True)

    def test_manager_can_set_amenities(self):
        manager = User.objects.create_user(username="morgan", is_staff=True)
        self.client.force_login(manager)
        space = self.plain
        response = self.client.post(
            reverse("space_edit", args=[space.pk]),
            {
                "library": space.library.pk,
                "name": space.name,
                "space_type": space.space_type,
                "floor": space.floor,
                "capacity": space.capacity,
                "has_whiteboard": "on",
            },
        )
        self.assertRedirects(response, reverse("space_manage"))
        space.refresh_from_db()
        self.assertTrue(space.has_whiteboard)
        self.assertFalse(space.has_outlets)

    def test_seeded_spaces_have_amenities_populated(self):
        for field in Space.AMENITY_FIELDS:
            matching = self.listed_names({"amenity": [field]})
            self.assertTrue(matching, f"Expected at least one seeded space with {field}")
            self.assertTrue(
                Space.objects.filter(**{field: False}).exists(),
                f"Expected at least one space without {field}",
            )

        brown_155 = Space.objects.get(name="Brown 155")
        self.assertTrue(brown_155.has_outlets)
        self.assertTrue(brown_155.has_whiteboard)
        self.assertTrue(brown_155.has_natural_light)
        self.assertFalse(brown_155.is_quiet)

        sensory = Space.objects.get(name="Brown 145 - Sensory Room")
        self.assertTrue(sensory.is_quiet)
        self.assertFalse(sensory.has_outlets)
        self.assertFalse(sensory.has_whiteboard)

        clemons_226 = Space.objects.get(name="Clemons 226")
        self.assertTrue(clemons_226.has_outlets)
        self.assertFalse(clemons_226.has_whiteboard)
