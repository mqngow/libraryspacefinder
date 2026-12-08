from datetime import datetime, timedelta
from unittest import mock

from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from spaces.models import Space
from spaces.scraper import (
    LIBCAL_TIMEZONE,
    compute_space_status,
    refresh_if_stale,
    refresh_libcal_availability,
)


class LibCalAvailabilityScraperTests(TestCase):
    """Spaces linked to UVA LibCal update their availability via scraper or manual trigger."""

    def setUp(self):
        self.space = Space.objects.filter(name="318 C").first()
        self.now = datetime(2026, 11, 7, 14, 15, 0, tzinfo=LIBCAL_TIMEZONE)

    def test_seeded_spaces_have_reservation_urls_and_libcal_ids(self):
        self.assertIsNotNone(self.space)
        self.assertEqual(self.space.libcal_eid, 168175)
        self.assertEqual(self.space.libcal_lid, 1076)
        self.assertEqual(
            self.space.reservation_url, "https://cal.lib.virginia.edu/space/168175"
        )

        response = self.client.get(reverse("space_list"), {"q": "318 C"})
        self.assertContains(response, "https://cal.lib.virginia.edu/space/168175")
        self.assertContains(response, "Reserve on UVA LibCal")

    def test_compute_space_status_distinguishes_available_and_occupied(self):
        slots = [
            {
                "itemId": 168175,
                "start": "2026-11-07 14:00:00",
                "end": "2026-11-07 14:30:00",
                "className": "s-lc-eq-checkout",
            },
            {
                "itemId": 168177,
                "start": "2026-11-07 14:00:00",
                "end": "2026-11-07 14:30:00",
            },
        ]
        self.assertEqual(
            compute_space_status(slots, 168175, now=self.now),
            Space.AvailabilityStatus.OCCUPIED,
        )
        self.assertEqual(
            compute_space_status(slots, 168177, now=self.now),
            Space.AvailabilityStatus.AVAILABLE,
        )

    @mock.patch("spaces.scraper.fetch_location_slots")
    def test_refresh_libcal_availability_updates_database(self, mock_fetch):
        mock_fetch.return_value = [
            {
                "itemId": self.space.libcal_eid,
                "start": "2026-11-07 18:00:00",
                "end": "2026-11-07 18:30:00",
            }
        ]
        updated = refresh_libcal_availability(now=self.now)
        self.assertGreater(updated, 0)
        self.space.refresh_from_db()
        self.assertEqual(
            self.space.availability_status, Space.AvailabilityStatus.AVAILABLE
        )
        self.assertEqual(self.space.earliest_available_time, "6:00 PM")
        self.assertEqual(
            self.space.availability_label, "Available today (earliest: 6:00 PM)"
        )
        self.assertEqual(self.space.availability_updated_at, self.now)

    @mock.patch("spaces.scraper.fetch_location_slots")
    def test_refresh_if_stale_respects_15_minute_interval(self, mock_fetch):
        mock_fetch.return_value = []
        refresh_if_stale(now=self.now)
        self.assertTrue(mock_fetch.called)

        mock_fetch.reset_mock()
        # 5 minutes later: not stale, should not scrape again
        refresh_if_stale(now=self.now + timedelta(minutes=5))
        self.assertFalse(mock_fetch.called)

        # 16 minutes later: stale, should scrape again
        refresh_if_stale(now=self.now + timedelta(minutes=16))
        self.assertTrue(mock_fetch.called)

    @mock.patch("spaces.scraper.fetch_location_slots")
    def test_manual_trigger_and_management_command(self, mock_fetch):
        mock_fetch.return_value = []
        response = self.client.post(reverse("refresh_availability"), follow=True)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Updated live availability from UVA LibCal")

        mock_fetch.reset_mock()
        call_command("scrape_availability")
        self.assertTrue(mock_fetch.called)


    @mock.patch("spaces.scraper.fetch_location_slots")
    def test_date_and_time_filter_returns_only_available_spaces(self, mock_fetch):
        # 318 C (168175) is occupied at 14:00, 318 D (168177) is available at 14:00
        mock_fetch.return_value = [
            {
                "itemId": 168175,
                "start": "2026-11-09 14:00:00",
                "end": "2026-11-09 14:30:00",
                "className": "s-lc-eq-checkout",
            },
            {
                "itemId": 168177,
                "start": "2026-11-09 14:00:00",
                "end": "2026-11-09 14:30:00",
            },
        ]

        by_date_and_time = self.client.get(
            reverse("space_list"),
            {"date": "2026-11-09", "time": "14:00"},
        )
        self.assertContains(by_date_and_time, "318 D")
        self.assertNotContains(by_date_and_time, "318 C")
        self.assertContains(by_date_and_time, "Available on 2026-11-09 at 14:00")

        by_date_only = self.client.get(
            reverse("space_list"),
            {"date": "2026-11-09"},
        )
        self.assertContains(by_date_only, "318 D")
        self.assertNotContains(by_date_only, "318 C")
        self.assertContains(by_date_only, "Available on 2026-11-09")

    def test_available_only_toggle_filters_to_available_spaces(self):
        Space.objects.update(
            availability_status=Space.AvailabilityStatus.OCCUPIED
        )
        self.space.availability_status = Space.AvailabilityStatus.AVAILABLE
        self.space.earliest_available_time = "Now"
        self.space.save(
            update_fields=["availability_status", "earliest_available_time"]
        )

        response = self.client.get(reverse("space_list"), {"available": "1"})
        self.assertContains(response, "318 C")

    @mock.patch("spaces.scraper.fetch_location_slots")
    def test_booking_link_includes_searched_date_and_duration_filter(self, mock_fetch):
        space_318d = Space.objects.get(name="318 D")
        # 318 C (168175) has only one 30-min slot at 14:00; 318 D (168177) has 1 hour (14:00-15:00)
        mock_fetch.return_value = [
            {
                "itemId": 168175,
                "start": "2026-11-10 14:00:00",
                "end": "2026-11-10 14:30:00",
            },
            {
                "itemId": 168177,
                "start": "2026-11-10 14:00:00",
                "end": "2026-11-10 14:30:00",
            },
            {
                "itemId": 168177,
                "start": "2026-11-10 14:30:00",
                "end": "2026-11-10 15:00:00",
            },
        ]

        # Searching for 60 min on 2026-11-10 keeps only 318 D and appends ?date=2026-11-10 to its LibCal link.
        response = self.client.get(
            reverse("space_list"),
            {"date": "2026-11-10", "duration": "60"},
        )
        self.assertContains(response, "318 D")
        self.assertNotContains(response, "318 C")
        self.assertContains(
            response,
            f'href="{space_318d.reservation_url}?date=2026-11-10"',
        )
        self.assertContains(response, "Available on 2026-11-10 (earliest 2:00 PM)")

    def test_min_capacity_filter_returns_only_large_enough_spaces(self):
        space_318d = Space.objects.get(name="318 D")
        self.space.capacity = 2
        self.space.save(update_fields=["capacity"])
        space_318d.capacity = 6
        space_318d.save(update_fields=["capacity"])

        response = self.client.get(reverse("space_list"), {"min_capacity": "5"})
        self.assertContains(response, "318 D")
        self.assertNotContains(response, "318 C")

    @mock.patch("spaces.scraper.fetch_location_slots")
    def test_available_only_uses_searched_date_when_date_provided(self, mock_fetch):
        Space.objects.update(availability_status=Space.AvailabilityStatus.OCCUPIED)
        mock_fetch.return_value = [
            {
                "itemId": 168175,
                "start": "2026-11-10 14:00:00",
                "end": "2026-11-10 14:30:00",
            },
        ]

        page = self.client.get(reverse("space_list"))
        self.assertContains(page, "Available only")
        self.assertNotContains(page, "Available today only")

        filtered = self.client.get(
            reverse("space_list"),
            {"available": "1", "date": "2026-11-10"},
        )
        self.assertContains(filtered, "318 C")
        self.assertNotContains(filtered, "318 D")
