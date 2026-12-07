from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.karma import badge_for, next_badge, points_for
from accounts.models import KarmaAward
from spaces.models import CrowdRating, Library

User = get_user_model()


class KarmaRewardTests(TestCase):
    """Signed-in students earn karma when another student confirms a crowd report."""

    def setUp(self):
        self.shannon = Library.objects.get(name="Edgar Shannon Library")
        self.clemons = Library.objects.get(name="Clemons Library")
        self.alex = User.objects.create_user(
            username="alex", first_name="Alex", last_name="Chen"
        )
        self.jordan = User.objects.create_user(
            username="jordan", first_name="Jordan", last_name="Lee"
        )
        self.alex_client = Client()
        self.jordan_client = Client()
        self.alex_client.force_login(self.alex)
        self.jordan_client.force_login(self.jordan)

    def rate(self, client, library, score):
        return client.post(
            reverse("rate_library_crowd", args=[library.pk]),
            {"score": str(score)},
            follow=True,
        )

    def test_status_badges_follow_karma_thresholds(self):
        self.assertEqual(badge_for(0), "Newcomer")
        self.assertEqual(badge_for(9), "Newcomer")
        self.assertEqual(badge_for(10), "Contributor")
        self.assertEqual(badge_for(29), "Contributor")
        self.assertEqual(badge_for(30), "Scout")
        self.assertEqual(badge_for(59), "Scout")
        self.assertEqual(badge_for(60), "Guide")
        self.assertEqual(badge_for(99), "Guide")
        self.assertEqual(badge_for(100), "Legend")
        self.assertEqual(badge_for(250), "Legend")
        self.assertEqual(next_badge(0), ("Contributor", 10))
        self.assertEqual(next_badge(10), ("Scout", 20))
        self.assertEqual(next_badge(100), (None, None))

    def test_anonymous_report_does_not_earn_karma(self):
        rate_url = reverse("rate_library_crowd", args=[self.shannon.pk])
        post_response = self.client.post(rate_url, {"score": "4"})

        self.assertEqual(post_response.status_code, 302)
        self.assertIn(reverse("account_login"), post_response["Location"])
        self.assertEqual(CrowdRating.objects.count(), 0)
        self.assertEqual(KarmaAward.objects.count(), 0)

        home_response = self.client.get(reverse("home"))
        self.assertContains(home_response, "Log in to start earning karma")
        self.assertNotContains(home_response, "Newcomer")
        self.assertNotContains(home_response, reverse("profile"))

    def test_a_lone_report_waits_for_confirmation(self):
        response = self.rate(self.jordan_client, self.shannon, 4)

        self.assertContains(response, "earn 10 karma when another")
        self.assertContains(response, "Newcomer · 0 karma")
        self.assertContains(response, "10 more to reach Contributor")
        self.assertContains(response, "No verified reports yet")
        self.assertNotContains(response, "Jordan Lee")
        self.assertEqual(points_for(self.jordan), 0)
        self.assertContains(
            self.jordan_client.get(reverse("space_list")), "Newcomer · 0 karma"
        )
        profile = self.jordan_client.get(reverse("profile"))
        self.assertContains(profile, 'class="karma-value">0<')
        self.assertContains(profile, "No karma yet")

    def test_a_matching_report_verifies_both_students(self):
        CrowdRating.objects.create(library=self.shannon, user=self.alex, score=8)
        response = self.rate(self.jordan_client, self.shannon, 8)

        self.assertContains(response, "this update is verified")
        self.assertContains(response, "You earned 10 karma")
        self.assertContains(response, "Status: Contributor (10 total).")
        self.assertContains(response, "Contributor · 10 karma")
        self.assertEqual(points_for(self.alex), 10)
        self.assertEqual(points_for(self.jordan), 10)
        body = response.content.decode()
        self.assertLess(body.index("Alex Chen"), body.index("Jordan Lee"))

        profile = self.alex_client.get(reverse("profile"))
        self.assertContains(profile, 'class="karma-value">10<')
        self.assertContains(profile, 'class="role-badge">Contributor<')
        self.assertContains(profile, "Verified crowd report")
        self.assertContains(profile, "Edgar Shannon Library")
        self.assertNotContains(profile, "No karma yet")

    def test_a_score_within_one_point_verifies_and_two_points_does_not(self):
        CrowdRating.objects.create(library=self.shannon, user=self.alex, score=5)
        close = self.rate(self.jordan_client, self.clemons, 4)
        self.assertContains(close, "earn 10 karma when another")
        self.assertEqual(KarmaAward.objects.count(), 0)

        confirmed = self.rate(self.jordan_client, self.shannon, 4)
        self.assertContains(confirmed, "You earned 10 karma")
        self.assertEqual(points_for(self.alex), 10)
        self.assertEqual(points_for(self.jordan), 10)

        CrowdRating.objects.create(library=self.clemons, user=self.alex, score=2)
        apart = self.rate(self.jordan_client, self.clemons, 4)
        self.assertContains(apart, "earn 10 karma when another")
        self.assertEqual(points_for(self.alex), 10)
        self.assertEqual(points_for(self.jordan), 10)

    def test_a_student_cannot_confirm_their_own_report(self):
        self.rate(self.jordan_client, self.shannon, 4)
        self.rate(self.jordan_client, self.shannon, 4)

        self.assertEqual(KarmaAward.objects.count(), 0)

    def test_a_report_older_than_an_hour_does_not_verify(self):
        old = CrowdRating.objects.create(
            library=self.shannon, user=self.alex, score=5
        )
        CrowdRating.objects.filter(pk=old.pk).update(
            created_at=timezone.now() - timedelta(hours=1, minutes=1)
        )

        response = self.rate(self.jordan_client, self.shannon, 5)

        self.assertContains(response, "earn 10 karma when another")
        self.assertEqual(KarmaAward.objects.count(), 0)

    def test_karma_is_once_per_library_per_hour_and_each_library_counts(self):
        CrowdRating.objects.create(library=self.shannon, user=self.alex, score=6)
        self.rate(self.jordan_client, self.shannon, 6)
        again = self.rate(self.jordan_client, self.shannon, 6)

        self.assertContains(again, "already earned karma")
        self.assertEqual(points_for(self.jordan), 10)
        self.assertEqual(points_for(self.alex), 10)

        waiting = self.rate(self.jordan_client, self.clemons, 3)
        self.assertContains(waiting, "earn 10 karma when another")
        self.rate(self.alex_client, self.clemons, 3)

        self.assertEqual(points_for(self.jordan), 20)
        self.assertEqual(points_for(self.alex), 20)
        self.assertEqual(badge_for(points_for(self.jordan)), "Contributor")

    def test_leaderboard_escapes_names(self):
        user = User.objects.create_user(
            username="trick", first_name="<script>alert(1)</script>"
        )
        KarmaAward.objects.create(
            user=user,
            library=self.shannon,
            points=10,
            reason=KarmaAward.Reason.VERIFIED_CROWD_REPORT,
        )

        response = self.client.get(reverse("home"))

        self.assertNotContains(response, "<script>alert(1)</script>")
        self.assertContains(response, "&lt;script&gt;alert(1)&lt;/script&gt;")
