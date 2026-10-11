from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from spaces.models import Library, Space

User = get_user_model()


class SpaceListingTests(TestCase):
    """The public listing shows library name, location, and space details."""

    @classmethod
    def setUpTestData(cls):
        cls.library = Library.objects.create(
            name="Test Library North",
            location="100 Test Hall",
        )
        cls.space = Space.objects.create(
            library=cls.library,
            name="North Window Nook",
            space_type=Space.SpaceType.QUIET_AREA,
            floor="2",
            capacity=12,
            description="Quiet seats along the north windows.",
        )
        cls.other = Space.objects.create(
            library=Library.objects.create(
                name="Test Library South",
                location="200 Test Hall",
            ),
            name="South Study Room",
            space_type=Space.SpaceType.STUDY_ROOM,
            floor="1",
            capacity=4,
            description="A small reservable room.",
        )

    def test_anyone_can_open_the_listing(self):
        response = self.client.get(reverse("space_list"))

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "spaces/space_list.html")

    def test_shows_library_name_location_and_space_details(self):
        response = self.client.get(reverse("space_list"))

        self.assertContains(response, "North Window Nook")
        self.assertContains(response, "Test Library North")
        self.assertContains(response, "100 Test Hall")
        self.assertContains(response, "Quiet area")
        self.assertContains(response, "Floor 2")
        self.assertContains(response, "Capacity 12")
        self.assertContains(response, "Quiet seats along the north windows.")

    def test_seeded_list_includes_published_spaces_only(self):
        response = self.client.get(reverse("space_list"))

        self.assertContains(response, "Edgar Shannon Library")
        self.assertContains(response, "160 McCormick Road")
        self.assertContains(response, "318 G")
        self.assertContains(response, "Clemons 220")
        self.assertContains(response, "Brown 155")
        self.assertContains(response, "L016")
        self.assertContains(response, "This list is not exhaustive.")
        self.assertNotContains(response, "Alderman")
        self.assertNotContains(response, "Clark Library")
        self.assertNotContains(response, "Group Study 301")
        self.assertNotContains(response, "Quiet Reading Room")

    def test_search_matches_library_name_location_and_space(self):
        by_library = self.client.get(reverse("space_list"), {"q": "Test Library North"})
        self.assertContains(by_library, "North Window Nook")
        self.assertNotContains(by_library, "South Study Room")

        by_location = self.client.get(reverse("space_list"), {"q": "200 Test Hall"})
        self.assertContains(by_location, "South Study Room")
        self.assertNotContains(by_location, "North Window Nook")

        by_space = self.client.get(reverse("space_list"), {"q": "window nook"})
        self.assertContains(by_space, "Test Library North")
        self.assertNotContains(by_space, "South Study Room")

    def test_type_filter_limits_the_list(self):
        response = self.client.get(
            reverse("space_list"),
            {"q": "Test Library", "type": Space.SpaceType.STUDY_ROOM},
        )

        self.assertContains(response, "South Study Room")
        self.assertNotContains(response, "North Window Nook")

    def test_unknown_type_is_ignored(self):
        response = self.client.get(reverse("space_list"), {"type": "not-a-type"})

        self.assertContains(response, "North Window Nook")
        self.assertContains(response, "South Study Room")

    def test_search_with_no_match_says_so(self):
        response = self.client.get(reverse("space_list"), {"q": "no-such-space-xyz"})

        self.assertContains(response, "No spaces match your search.")
        self.assertNotContains(response, "North Window Nook")

    def test_escapes_space_and_library_names(self):
        library = Library.objects.create(
            name="<script>library</script>",
            location="Safe Hall",
        )
        Space.objects.create(
            library=library,
            name="<script>alert(1)</script>",
            space_type=Space.SpaceType.OPEN_SEATING,
            floor="1",
            capacity=1,
        )

        response = self.client.get(reverse("space_list"), {"q": "Safe Hall"})

        self.assertNotContains(response, "<script>alert(1)</script>")
        self.assertNotContains(response, "<script>library</script>")
        self.assertContains(response, "&lt;script&gt;alert(1)&lt;/script&gt;")
        self.assertContains(response, "&lt;script&gt;library&lt;/script&gt;")

    def test_home_links_to_the_listing(self):
        response = self.client.get(reverse("home"))

        self.assertContains(response, f'href="{reverse("space_list")}"')

    def test_anonymous_and_students_do_not_see_manage_spaces(self):
        anonymous = self.client.get(reverse("space_list"))
        self.assertNotContains(anonymous, "Manage Spaces")

        student = User.objects.create_user(username="riley")
        self.client.force_login(student)
        signed_in = self.client.get(reverse("space_list"))
        self.assertNotContains(signed_in, "Manage Spaces")

        home = self.client.get(reverse("home"))
        self.assertNotContains(home, "Manage Spaces")

    def test_library_manager_sees_manage_spaces(self):
        self.client.force_login(
            User.objects.create_user(username="morgan", is_staff=True)
        )

        listing = self.client.get(reverse("space_list"))
        home = self.client.get(reverse("home"))

        manage_url = reverse("space_manage")
        self.assertContains(listing, f'href="{manage_url}"')
        self.assertContains(home, f'href="{manage_url}"')
