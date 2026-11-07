"""Karma for crowd reports that another signed-in student confirms.

A report is verified when a different signed-in student submits a score
within one point for the same library during the same hour. Each person
earns points once per library per hour, which is what advances status badges.
"""

from datetime import timedelta

from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import Sum
from django.utils import timezone

from spaces.models import CrowdRating, display_name

from .models import KarmaAward

POINTS_FOR_VERIFIED_REPORT = 10
AGREEMENT_WINDOW = timedelta(hours=1)
SCORE_TOLERANCE = 1

# Thresholds are the lifetime karma required for each status badge.
BADGES = (
    (0, "Newcomer"),
    (10, "Contributor"),
    (30, "Scout"),
    (60, "Guide"),
    (100, "Legend"),
)


class CrowdKarmaResult:
    def __init__(self, earned, already_awarded):
        self.earned = earned
        self.already_awarded = already_awarded


def badge_for(points):
    current = BADGES[0][1]
    for threshold, name in BADGES:
        if points >= threshold:
            current = name
        else:
            break
    return current


def next_badge(points):
    for threshold, name in BADGES:
        if threshold > points:
            return name, threshold - points
    return None, None


def points_for(user):
    total = user.karma_awards.aggregate(total=Sum("points"))["total"]
    return total or 0


def summary(user):
    # Reused by the view that builds the flash message and by the template
    # context processor on the same request.
    cached = getattr(user, "_karma_summary", None)
    if cached is not None:
        return cached
    points = points_for(user)
    upcoming, remaining = next_badge(points)
    cached = {
        "points": points,
        "badge": badge_for(points),
        "next_badge": upcoming,
        "points_to_next": remaining,
    }
    user._karma_summary = cached
    return cached


def leaderboard(limit=5):
    rows = (
        get_user_model()
        .objects.annotate(karma_points=Sum("karma_awards__points"))
        .filter(karma_points__gt=0)
        .order_by("-karma_points", "username")[:limit]
    )
    return [
        {
            "name": display_name(row),
            "points": row.karma_points,
            "badge": badge_for(row.karma_points),
        }
        for row in rows
    ]


def _grant(rating, cutoff):
    if not rating.user_id:
        return 0
    with transaction.atomic():
        if KarmaAward.objects.filter(rating=rating).exists():
            return 0
        if KarmaAward.objects.filter(
            user_id=rating.user_id,
            library_id=rating.library_id,
            created_at__gte=cutoff,
        ).exists():
            return 0
        KarmaAward.objects.create(
            user_id=rating.user_id,
            library_id=rating.library_id,
            rating=rating,
            points=POINTS_FOR_VERIFIED_REPORT,
            reason=KarmaAward.Reason.VERIFIED_CROWD_REPORT,
        )
    return POINTS_FOR_VERIFIED_REPORT


def record_crowd_report(rating):
    """Award karma for this report when another student already agrees."""
    if not rating.user_id:
        return CrowdKarmaResult(0, False)

    cutoff = timezone.now() - AGREEMENT_WINDOW
    low = max(1, rating.score - SCORE_TOLERANCE)
    high = min(10, rating.score + SCORE_TOLERANCE)
    peers = list(
        CrowdRating.objects.filter(
            library_id=rating.library_id,
            created_at__gte=cutoff,
            user__isnull=False,
            score__gte=low,
            score__lte=high,
        )
        .exclude(user_id=rating.user_id)
        .order_by("created_at", "pk")
    )

    earned = 0
    if peers:
        earned = _grant(rating, cutoff)
        seen = set()
        for peer in peers:
            if peer.user_id in seen:
                continue
            seen.add(peer.user_id)
            _grant(peer, cutoff)

    already = earned == 0 and KarmaAward.objects.filter(
        user_id=rating.user_id,
        library_id=rating.library_id,
        created_at__gte=cutoff,
    ).exists()
    return CrowdKarmaResult(earned, already)
