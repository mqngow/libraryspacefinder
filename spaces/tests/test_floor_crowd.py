from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from spaces.models import CrowdRating, FloorCrowdReport, Library, Space

User = get_user_model()


class FloorCrowdTests(TestCase):
    """Students report each floor's crowd level with one tap (#8, #14),
    and see when it was last updated and how many students confirmed it (#7)."""

    @classmethod
    def setUpTestData(cls):
        cls.library = Library.objects.create(name="Floor Library", location="1 Floor Way")
        for name, floor in [("Room A", "1"), ("Room B", "1"), ("Room C", "Main floor")]:
            Space.objects.create(
                library=cls.library,
                name=name,
                space_type=Space.SpaceType.STUDY_ROOM,
                floor=floor,
                capacity=4,
            )
        cls.riley = User.objects.create_user(username="riley")
        cls.morgan = User.objects.create_user(username="morgan")

    def setUp(self):
        self.detail_url = reverse("library_detail", args=[self.library.pk])
        self.report_url = reverse("report_floor_crowd", args=[self.library.pk])

    def report(self, user, floor, level):
        self.client.force_login(user)
        return self.client.post(self.report_url, {"floor": floor, "level": level})

    def test_library_page_lists_each_floor_once(self):
        response = self.client.get(self.detail_url)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Floor 1", count=1)
        self.assertContains(response, "Main floor", count=1)
        self.assertContains(response, "No reports in the past hour", count=2)

    def test_one_tap_report_updates_the_floor_for_everyone(self):
        response = self.report(self.riley, "1", "busy")
        self.assertRedirects(response, self.detail_url)
        self.assertEqual(FloorCrowdReport.objects.get().level, "busy")

        self.client.logout()
        response = self.client.get(self.detail_url)
        self.assertContains(response, "Busy")
        self.assertContains(response, "Updated 0\xa0minutes ago")
        self.assertContains(response, "Confirmed by 1 student<")

    def test_confirmations_count_different_students_with_the_latest_level(self):
        self.report(self.riley, "1", "full")
        self.report(self.riley, "1", "full")  # the same student only counts once
        self.report(self.morgan, "1", "full")
        response = self.client.get(self.detail_url)
        self.assertContains(response, "Confirmed by 2 students")

        # A newer, different report becomes the current level.
        self.report(self.riley, "1", "empty")
        response = self.client.get(self.detail_url)
        self.assertContains(response, "Empty")
        self.assertContains(response, "Confirmed by 1 student<")

    def test_reports_older_than_an_hour_are_ignored(self):
        self.report(self.riley, "1", "full")
        FloorCrowdReport.objects.update(created_at=timezone.now() - timedelta(hours=2))
        response = self.client.get(self.detail_url)
        self.assertContains(response, "No reports in the past hour", count=2)

    def test_reporting_requires_login(self):
        response = self.client.post(self.report_url, {"floor": "1", "level": "busy"})
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("account_login"), response["Location"])
        self.assertFalse(FloorCrowdReport.objects.exists())

    def test_unknown_floor_or_level_is_rejected(self):
        self.assertEqual(self.report(self.riley, "9", "busy").status_code, 400)
        self.assertEqual(self.report(self.riley, "1", "packed").status_code, 400)
        self.assertFalse(FloorCrowdReport.objects.exists())

    def test_home_shows_when_library_crowd_rating_was_last_updated(self):
        CrowdRating.objects.create(library=self.library, score=5)
        response = self.client.get(reverse("home"))
        self.assertContains(response, "Updated 0\xa0minutes ago")
        self.assertContains(response, self.detail_url)

    def test_clemons_library_lists_all_four_floors_and_accepts_reports(self):
        clemons = Library.objects.get(name="Clemons Library")
        detail = reverse("library_detail", args=[clemons.pk])
        response = self.client.get(detail)
        for floor_num in ("1", "2", "3", "4"):
            self.assertContains(response, f"Floor {floor_num}")

        self.client.force_login(self.riley)
        post = self.client.post(
            reverse("report_floor_crowd", args=[clemons.pk]),
            {"floor": "4", "level": "busy"},
        )
        self.assertRedirects(post, detail)
        self.assertTrue(
            FloorCrowdReport.objects.filter(
                library=clemons, floor="4", user=self.riley, level="busy"
            ).exists()
        )

    def test_library_detail_shows_empty_heatmap_before_ratings(self):
        response = self.client.get(self.detail_url)
        self.assertContains(response, "Historical Crowd Trends &amp; Peak Hours")
        self.assertContains(response, "No historical crowd ratings yet.")

    def test_library_detail_builds_peak_hour_heatmap_from_historical_ratings(self):
        from datetime import datetime
        from zoneinfo import ZoneInfo

        eastern = ZoneInfo("America/New_York")
        quiet_rating = CrowdRating.objects.create(library=self.library, score=2)
        busy_rating_one = CrowdRating.objects.create(library=self.library, score=8)
        busy_rating_two = CrowdRating.objects.create(library=self.library, score=10)

        # Monday 9:00 AM ET -> 8-10 AM bucket (avg 2.0)
        CrowdRating.objects.filter(pk=quiet_rating.pk).update(
            created_at=datetime(2026, 11, 9, 9, 0, tzinfo=eastern)
        )
        # Wednesday 2:30 PM ET -> 2-4 PM bucket (avg 9.0)
        CrowdRating.objects.filter(pk__in=[busy_rating_one.pk, busy_rating_two.pk]).update(
            created_at=datetime(2026, 11, 11, 14, 30, tzinfo=eastern)
        )

        response = self.client.get(self.detail_url)
        self.assertContains(response, "Based on 3 ratings")
        self.assertContains(response, "Quietest recorded: Mon 8-10 AM (2.0/10)")
        self.assertContains(response, "Peak crowd: Wed 2-4 PM (9.0/10)")
        self.assertContains(response, 'class="heat-cell heat-low"')
        self.assertContains(response, 'class="heat-cell heat-high"')
