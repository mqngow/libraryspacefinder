from datetime import timedelta

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from spaces.models import CrowdRating, Library, Space


class HomeCrowdAndAvailabilityCounterTests(TestCase):
    """Home page shows per-library available space counts and 1-hour average crowd ratings."""

    def setUp(self):
        self.library = Library.objects.filter(name="Edgar Shannon Library").first()
        self.space = self.library.spaces.first()

    def test_home_displays_available_spaces_counter_per_library(self):
        self.library.spaces.update(
            availability_status=Space.AvailabilityStatus.OCCUPIED,
            earliest_available_time="",
        )
        self.space.availability_status = Space.AvailabilityStatus.AVAILABLE
        self.space.earliest_available_time = "6:00 PM"
        self.space.save(
            update_fields=["availability_status", "earliest_available_time"]
        )

        total = self.library.spaces.count()
        response = self.client.get(reverse("home"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(
            response,
            f"Available today (1 of {total} spaces · Earliest: 6:00 PM)",
        )

        self.library.spaces.update(
            availability_status=Space.AvailabilityStatus.OCCUPIED,
            earliest_available_time="",
        )
        response_none = self.client.get(reverse("home"))
        self.assertContains(
            response_none,
            f"No available bookings for today (0 of {total} spaces)",
        )

    def test_submitting_crowd_ratings_averages_over_last_hour_only(self):
        from django.contrib.auth import get_user_model

        User = get_user_model()
        first_user = User.objects.create_user(username="rater_one")
        second_user = User.objects.create_user(username="rater_two")
        url = reverse("rate_library_crowd", args=[self.library.pk])

        self.client.force_login(first_user)
        self.client.post(url, {"score": "8"})
        self.client.force_login(second_user)
        self.client.post(url, {"score": "4"})

        # An older rating from 2 hours ago should be excluded from the hourly average
        old = CrowdRating.objects.create(library=self.library, score=10)
        CrowdRating.objects.filter(pk=old.pk).update(
            created_at=timezone.now() - timedelta(hours=2)
        )

        response = self.client.get(reverse("home"))
        self.assertContains(response, "How crowded: 6.0 / 10 (2 reports this hour)")

    def test_invalid_crowd_score_is_rejected(self):
        from django.contrib.auth import get_user_model

        self.client.force_login(get_user_model().objects.create_user(username="validator"))
        url = reverse("rate_library_crowd", args=[self.library.pk])
        self.assertEqual(self.client.post(url, {"score": "0"}).status_code, 400)
        self.assertEqual(self.client.post(url, {"score": "11"}).status_code, 400)
        self.assertEqual(self.client.post(url, {"score": "abc"}).status_code, 400)
        self.assertEqual(CrowdRating.objects.count(), 0)

    def test_anonymous_crowd_rating_requires_login(self):
        url = reverse("rate_library_crowd", args=[self.library.pk])
        post = self.client.post(url, {"score": "5"})
        self.assertEqual(post.status_code, 302)
        self.assertIn(reverse("account_login"), post["Location"])
        self.assertEqual(CrowdRating.objects.count(), 0)

        home = self.client.get(reverse("home"))
        self.assertContains(home, f"to report how crowded {self.library.name} is right now.")
        self.assertNotContains(home, 'class="crowd-scale"')

    def test_signed_in_repeat_rating_within_hour_overwrites_previous_and_anchors_redirect(self):
        from django.contrib.auth import get_user_model

        user = get_user_model().objects.create_user(username="clemons_rater")
        self.client.force_login(user)
        url = reverse("rate_library_crowd", args=[self.library.pk])

        first = self.client.post(url, {"score": "3"})
        self.assertEqual(first.status_code, 302)
        self.assertEqual(first["Location"], f"{reverse('home')}#library-{self.library.pk}")

        second = self.client.post(url, {"score": "8"}, follow=True)
        self.assertEqual(CrowdRating.objects.filter(library=self.library, user=user).count(), 1)
        self.assertEqual(CrowdRating.objects.get(library=self.library, user=user).score, 8)
        self.assertContains(second, f"Updated your crowd rating to 8/10 for {self.library.name}.")
        self.assertContains(second, f'id="library-{self.library.pk}"')
        self.assertContains(second, "8.0 / 10 (1 report this hour)")
        self.assertRegex(second.content.decode(), r"Updated 0\xa0minutes ago \(\d{1,2}:\d{2} [AP]M\)")
