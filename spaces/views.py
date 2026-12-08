# Source / AI Citation
# Description: Space search filters (searched-date LibCal links, duration, min capacity), login-required crowd ratings with 1-hour overwrite, closure flash feedback, and peak-hour crowd heatmap
# AI Use: Updated with Google Antigravity (Gemini) on 2026-12-07.
#   Prompt: "Fix beta testing issues in spaces views: append searched date to LibCal links, add duration/capacity filters, require login and 1-hour overwrite on crowd ratings, add floor closure feedback, and add a peak-hour crowd heatmap."

from datetime import datetime, timedelta
import sys
from urllib.parse import urlencode

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.db.models import Avg, Count, Max, Q
from django.http import HttpResponseBadRequest
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from accounts.karma import POINTS_FOR_VERIFIED_REPORT, record_crowd_report, summary

from .forms import ConditionReplyForm, ConditionReportForm, SpaceForm
from .models import ConditionReport, CrowdRating, FloorCrowdReport, Library, Space
from .scraper import (
    get_available_spaces_for_datetime,
    refresh_if_stale,
    refresh_libcal_availability,
)


DURATION_CHOICES = [
    ("30", "30 min"),
    ("60", "1 hour"),
    ("120", "2 hours"),
    ("180", "3 hours"),
]
VALID_DURATIONS = {value for value, _ in DURATION_CHOICES}


def _build_booking_url(reservation_url, date_filter):
    """Append ?date=YYYY-MM-DD when a search date is active so LibCal opens on that day."""
    if not reservation_url or not date_filter:
        return reservation_url
    separator = "&" if "?" in reservation_url else "?"
    return f"{reservation_url}{separator}{urlencode({'date': date_filter})}"


def library_manager_required(view):
    """Staff accounts are library managers and may change spaces."""

    @login_required
    def wrapper(request, *args, **kwargs):
        if not request.user.is_staff:
            return render(request, "spaces/forbidden.html", status=403)
        return view(request, *args, **kwargs)

    return wrapper


def _earliest_time_sort_key(label):
    if label == "Now":
        return (0, 0)
    try:
        dt = datetime.strptime(label, "%I:%M %p")
        return (1, dt.hour * 60 + dt.minute)
    except ValueError:
        return (2, 0)


def home(request):
    """Home page showing per-library available space counts for today and 1-hour average crowd ratings."""
    if "test" not in sys.argv:
        refresh_if_stale()
    cutoff = timezone.now() - timedelta(hours=1)
    libraries = list(
        Library.objects.prefetch_related("spaces").annotate(
            total_spaces=Count("spaces", distinct=True),
            available_spaces=Count(
                "spaces",
                filter=Q(
                    spaces__is_closed=False,
                    spaces__availability_status=Space.AvailabilityStatus.AVAILABLE,
                ),
                distinct=True,
            ),
            crowd_avg=Avg(
                "crowd_ratings__score",
                filter=Q(crowd_ratings__created_at__gte=cutoff),
            ),
            crowd_count=Count(
                "crowd_ratings",
                filter=Q(crowd_ratings__created_at__gte=cutoff),
                distinct=True,
            ),
            crowd_updated_at=Max(
                "crowd_ratings__created_at",
                filter=Q(crowd_ratings__created_at__gte=cutoff),
            ),
        )
    )
    for lib in libraries:
        times = [
            s.earliest_available_time
            for s in lib.spaces.all()
            if not s.is_closed
            and s.availability_status == Space.AvailabilityStatus.AVAILABLE
            and s.earliest_available_time
        ]
        lib.earliest_time = min(times, key=_earliest_time_sort_key) if times else ""

    return render(
        request,
        "home.html",
        {
            "libraries": libraries,
            "crowd_scale": range(1, 11),
        },
    )


@login_required
@require_POST
def rate_library_crowd(request, pk):
    """Record a 1–10 crowd rating for a library from a signed-in user."""
    library = get_object_or_404(Library, pk=pk)
    try:
        score = int(request.POST.get("score", ""))
    except (TypeError, ValueError):
        return HttpResponseBadRequest("Choose a score from 1 to 10.")
    if not 1 <= score <= 10:
        return HttpResponseBadRequest("Choose a score from 1 to 10.")

    with transaction.atomic():
        updated_existing = False
        cutoff = timezone.now() - timedelta(hours=1)
        existing_rating = (
            CrowdRating.objects.filter(
                library=library,
                user=request.user,
                created_at__gte=cutoff,
            )
            .order_by("-created_at")
            .first()
        )
        if existing_rating is not None:
            # Overwrite the user's recent rating rather than stacking repeats in the hour.
            existing_rating.score = score
            existing_rating.created_at = timezone.now()
            existing_rating.save(update_fields=["score", "created_at"])
            rating = existing_rating
            updated_existing = True
        else:
            rating = CrowdRating.objects.create(
                library=library, user=request.user, score=score
            )
        result = record_crowd_report(rating)

    lead = "Updated your crowd rating to" if updated_existing else "Thanks! Recorded"
    info = summary(request.user)
    if result.earned:
        messages.success(
            request,
            f"{lead} {score}/10 for {library.name}. "
            "Another student confirmed a similar crowd level, so this "
            "update is verified. "
            f"You earned {result.earned} karma. "
            f"Status: {info['badge']} ({info['points']} total).",
        )
    elif result.already_awarded:
        messages.success(
            request,
            f"{lead} {score}/10 for {library.name}. "
            "You already earned karma for a verified crowd report at this "
            "library in the past hour. "
            f"Status: {info['badge']} ({info['points']} karma).",
        )
    else:
        messages.success(
            request,
            f"{lead} {score}/10 for {library.name}. "
            f"You'll earn {POINTS_FOR_VERIFIED_REPORT} karma when another "
            "signed-in student confirms a similar level within the hour.",
        )
    return redirect(f"{reverse('home')}#library-{library.pk}")


# Floor crowd reports older than this no longer count toward the current status.
FLOOR_CROWD_WINDOW = timedelta(hours=1)


def floor_statuses(library):
    """Return the current crowd status of each floor in a library.

    A floor's level is its most recent report from the past hour. "Confirmed by"
    counts the different students who reported that same level in that hour.
    """
    cutoff = timezone.now() - FLOOR_CROWD_WINDOW
    recent = list(library.floor_reports.filter(created_at__gte=cutoff))  # newest first
    floors = library.floor_names()

    statuses = []
    for floor in floors:
        reports = [r for r in recent if r.floor == floor]
        status = {"floor": floor, "latest": None, "confirmed_by": 0}
        if reports:
            latest = reports[0]
            status["latest"] = latest
            status["confirmed_by"] = len(
                {r.user_id for r in reports if r.level == latest.level}
            )
        statuses.append(status)
    return statuses


HEATMAP_DAYS = [
    (0, "Mon"),
    (1, "Tue"),
    (2, "Wed"),
    (3, "Thu"),
    (4, "Fri"),
    (5, "Sat"),
    (6, "Sun"),
]
HEATMAP_HOURS = [
    (8, "8-10 AM"),
    (10, "10-12 PM"),
    (12, "12-2 PM"),
    (14, "2-4 PM"),
    (16, "4-6 PM"),
    (18, "6-8 PM"),
    (20, "8-10 PM"),
    (22, "10 PM-12 AM"),
]


def build_crowd_heatmap(library):
    """Aggregate historical 1-10 crowd ratings by day of week and 2-hour local block."""
    buckets = {}
    total_ratings = 0
    for created_at, score in library.crowd_ratings.values_list("created_at", "score"):
        local_dt = timezone.localtime(created_at)
        total_ratings += 1
        if not 8 <= local_dt.hour <= 23:
            continue
        key = (local_dt.weekday(), (local_dt.hour // 2) * 2)
        buckets.setdefault(key, []).append(score)

    hour_labels = dict(HEATMAP_HOURS)
    rows = []
    populated_slots = []
    for day_idx, day_label in HEATMAP_DAYS:
        cells = []
        for hour_start, hour_label in HEATMAP_HOURS:
            scores = buckets.get((day_idx, hour_start), [])
            if scores:
                avg = round(sum(scores) / len(scores), 1)
                if avg <= 3.5:
                    tier = "low"
                elif avg <= 6.5:
                    tier = "medium"
                else:
                    tier = "high"
                cell = {
                    "avg": avg,
                    "count": len(scores),
                    "tier": tier,
                    "label": f"{avg:.1f}",
                }
                populated_slots.append(
                    {
                        "day": day_label,
                        "hour_label": hour_labels[hour_start],
                        "avg": avg,
                        "count": len(scores),
                    }
                )
            else:
                cell = {
                    "avg": None,
                    "count": 0,
                    "tier": "empty",
                    "label": "-",
                }
            cells.append(cell)
        rows.append({"day": day_label, "cells": cells})

    busiest = (
        max(populated_slots, key=lambda item: (item["avg"], item["count"]))
        if populated_slots
        else None
    )
    quietest = (
        min(populated_slots, key=lambda item: (item["avg"], -item["count"]))
        if populated_slots
        else None
    )
    return {
        "hours": [label for _, label in HEATMAP_HOURS],
        "rows": rows,
        "total_ratings": total_ratings,
        "busiest": busiest,
        "quietest": quietest,
    }


def library_detail(request, pk):
    """Show each floor's crowd level and historical peak-hour heatmap."""
    library = get_object_or_404(Library, pk=pk)
    return render(
        request,
        "spaces/library_detail.html",
        {
            "library": library,
            "floors": floor_statuses(library),
            "levels": FloorCrowdReport.Level.choices,
            "heatmap": build_crowd_heatmap(library),
        },
    )


@login_required
@require_POST
def report_floor_crowd(request, pk):
    """Record a one-tap Empty / Busy / Full report for one floor."""
    library = get_object_or_404(Library, pk=pk)
    floor = request.POST.get("floor", "")
    level = request.POST.get("level", "")
    if level not in FloorCrowdReport.Level.values:
        return HttpResponseBadRequest("Unknown crowd level.")
    if floor not in library.floor_names():
        return HttpResponseBadRequest("Unknown floor.")

    report = FloorCrowdReport.objects.create(
        library=library, floor=floor, user=request.user, level=level
    )
    messages.success(
        request,
        f"Thanks! Marked {floor} of {library.name} as {report.get_level_display()}.",
    )
    return redirect("library_detail", pk=library.pk)


def space_list(request):
    if "test" not in sys.argv or request.GET.get("auto_refresh") == "1":
        refresh_if_stale()
    query = request.GET.get("q", "").strip()
    space_type = request.GET.get("type", "").strip()
    available_only = request.GET.get("available") in ("1", "on", "true")
    date_filter = request.GET.get("date", "").strip()
    time_filter = request.GET.get("time", "").strip()
    duration = request.GET.get("duration", "30").strip()
    if duration not in VALID_DURATIONS:
        duration = "30"
    duration_minutes = int(duration)
    min_capacity = request.GET.get("min_capacity", "").strip()
    min_capacity_int = None
    if min_capacity:
        try:
            parsed_cap = int(min_capacity)
        except ValueError:
            parsed_cap = 0
        if parsed_cap > 0:
            min_capacity_int = parsed_cap
            min_capacity = str(parsed_cap)
        else:
            min_capacity = ""
    amenities = [f for f in request.GET.getlist("amenity") if f in Space.AMENITY_FIELDS]
    spaces = Space.objects.select_related("library").annotate(
        condition_report_count=Count("condition_reports")
    )

    if query:
        spaces = spaces.filter(
            Q(name__icontains=query)
            | Q(description__icontains=query)
            | Q(floor__icontains=query)
            | Q(library__name__icontains=query)
            | Q(library__location__icontains=query)
        )

    if space_type in Space.SpaceType.values:
        spaces = spaces.filter(space_type=space_type)
    else:
        space_type = ""

    if min_capacity_int:
        spaces = spaces.filter(capacity__gte=min_capacity_int)

    if amenities:
        # Only keep spaces that offer every selected amenity.
        spaces = spaces.filter(**{field: True for field in amenities})

    available_times = {}
    if date_filter:
        available_times = get_available_spaces_for_datetime(
            list(spaces),
            date_filter,
            time_filter,
            duration_minutes=duration_minutes,
        )
        if available_times is not None:
            spaces = spaces.filter(
                is_closed=False, libcal_eid__in=available_times.keys()
            )
        else:
            available_times = {}
            date_filter = ""
            time_filter = ""
    else:
        time_filter = ""

    if available_only and not date_filter:
        spaces = spaces.filter(
            is_closed=False,
            availability_status=Space.AvailabilityStatus.AVAILABLE,
        )

    space_list_items = list(spaces)
    for space in space_list_items:
        space.booking_url = _build_booking_url(space.reservation_url, date_filter)
        space.date_earliest_time = (
            available_times.get(space.libcal_eid, "") if date_filter else ""
        )

    return render(
        request,
        "spaces/space_list.html",
        {
            "spaces": space_list_items,
            "query": query,
            "space_type": space_type,
            "space_types": Space.SpaceType.choices,
            "available_only": available_only,
            "date_filter": date_filter,
            "time_filter": time_filter,
            "duration": duration,
            "duration_choices": DURATION_CHOICES,
            "min_capacity": min_capacity,
            "amenities": amenities,
            "amenity_choices": [
                (field, Space._meta.get_field(field).verbose_name)
                for field in Space.AMENITY_FIELDS
            ],
        },
    )


@require_POST
def refresh_availability(request):
    """Manually trigger the UVA LibCal availability scraper."""
    updated = refresh_libcal_availability()
    messages.success(
        request,
        f"Updated live availability from UVA LibCal for {updated} space(s).",
    )
    return redirect("space_list")


@library_manager_required
def space_manage(request):
    spaces = Space.objects.select_related("library")
    return render(
        request,
        "spaces/manage.html",
        {"spaces": spaces, "closure_reasons": Space.ClosureReason.choices},
    )


@library_manager_required
def space_create(request):
    if request.method == "POST":
        form = SpaceForm(request.POST)
        if form.is_valid():
            form.save()
            return redirect("space_manage")
    else:
        form = SpaceForm()
    return render(
        request,
        "spaces/space_form.html",
        {"form": form, "heading": "Add a space"},
    )


@library_manager_required
def space_edit(request, pk):
    space = get_object_or_404(Space, pk=pk)
    if request.method == "POST":
        form = SpaceForm(request.POST, instance=space)
        if form.is_valid():
            form.save()
            return redirect("space_manage")
    else:
        form = SpaceForm(instance=space)
    return render(
        request,
        "spaces/space_form.html",
        {"form": form, "heading": "Edit space", "space": space},
    )


@library_manager_required
def space_delete(request, pk):
    space = get_object_or_404(Space, pk=pk)
    if request.method == "POST":
        space.delete()
        return redirect("space_manage")
    return render(request, "spaces/space_confirm_delete.html", {"space": space})


@require_POST
@library_manager_required
def floor_closure(request, pk):
    """Close or reopen every space on the same library floor as this space."""
    space = get_object_or_404(Space, pk=pk)
    reason = request.POST.get("closure_reason", "")
    if reason and reason not in Space.ClosureReason.values:
        return HttpResponseBadRequest("Unknown closure reason.")
    updated_count = Space.objects.filter(
        library=space.library, floor=space.floor
    ).update(
        is_closed=bool(reason),
        closure_reason=reason,
    )
    floor_label = (
        space.floor if "floor" in space.floor.lower() else f"Floor {space.floor}"
    )
    if reason:
        reason_label = Space.ClosureReason(reason).label
        messages.success(
            request,
            f"Closed {updated_count} space(s) on {space.library.name} {floor_label} ({reason_label}).",
        )
    else:
        messages.success(
            request,
            f"Reopened {updated_count} space(s) on {space.library.name} {floor_label}.",
        )
    return redirect("space_manage")


def _get_space(pk):
    return get_object_or_404(Space.objects.select_related("library"), pk=pk)


def _reply_prefix(report_id):
    return f"reply-{report_id}"


def _render_space_detail(
    request, space, report_form=None, reply_form=None, reply_report_id=None
):
    reports = list(
        space.condition_reports.select_related("author__profile").prefetch_related(
            "replies__author__profile",
        )
    )
    for report in reports:
        if reply_form is not None and report.pk == reply_report_id:
            report.reply_form = reply_form
        else:
            report.reply_form = ConditionReplyForm(prefix=_reply_prefix(report.pk))
    return render(
        request,
        "spaces/space_detail.html",
        {
            "space": space,
            "reports": reports,
            "report_form": report_form or ConditionReportForm(),
            "reply_report_id": reply_report_id,
        },
    )


def space_detail(request, pk):
    """Show a space and the condition-report threads underneath it."""
    return _render_space_detail(request, _get_space(pk))


@login_required
@require_POST
def condition_report_create(request, pk):
    space = _get_space(pk)
    form = ConditionReportForm(request.POST, request.FILES)
    if form.is_valid():
        report = form.save(commit=False)
        report.space = space
        report.author = request.user
        report.save()
        messages.success(request, "Condition report posted.")
        return redirect(
            f"{reverse('space_detail', args=[space.pk])}#report-{report.pk}"
        )
    return _render_space_detail(request, space, report_form=form)


@login_required
@require_POST
def condition_reply(request, pk, report_pk):
    space = _get_space(pk)
    report = get_object_or_404(ConditionReport, pk=report_pk, space=space)
    form = ConditionReplyForm(request.POST, prefix=_reply_prefix(report.pk))
    if form.is_valid():
        reply = form.save(commit=False)
        reply.report = report
        reply.author = request.user
        reply.save()
        messages.success(request, "Reply posted.")
        return redirect(
            f"{reverse('space_detail', args=[space.pk])}#report-{report.pk}"
        )
    return _render_space_detail(
        request,
        space,
        reply_form=form,
        reply_report_id=report.pk,
    )


@login_required
@require_POST
def condition_report_delete(request, pk, report_pk):
    space = _get_space(pk)
    report = get_object_or_404(ConditionReport, pk=report_pk, space=space)
    if not report.can_delete(request.user):
        return render(request, "spaces/forbidden.html", status=403)
    report.delete()
    messages.success(request, "Condition report deleted.")
    return redirect("space_detail", pk=space.pk)
