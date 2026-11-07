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
        url = reverse("rate_library_crowd", args=[self.library.pk])
        self.client.post(url, {"score": "8"})
        self.client.post(url, {"score": "4"})

        # An older rating from 2 hours ago should be excluded from the hourly average
        old = CrowdRating.objects.create(library=self.library, score=10)
        CrowdRating.objects.filter(pk=old.pk).update(
            created_at=timezone.now() - timedelta(hours=2)
        )

        response = self.client.get(reverse("home"))
        self.assertContains(response, "How crowded: 6.0 / 10 (2 reports this hour)")

    def test_invalid_crowd_score_is_rejected(self):
        url = reverse("rate_library_crowd", args=[self.library.pk])
        self.assertEqual(self.client.post(url, {"score": "0"}).status_code, 400)
        self.assertEqual(self.client.post(url, {"score": "11"}).status_code, 400)
        self.assertEqual(self.client.post(url, {"score": "abc"}).status_code, 400)
        self.assertEqual(CrowdRating.objects.count(), 0)
