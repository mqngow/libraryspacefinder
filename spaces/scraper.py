from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import requests
from django.utils import timezone

from .models import Space

LIBCAL_BASE_URL = "https://cal.lib.virginia.edu"
LIBCAL_GRID_URL = f"{LIBCAL_BASE_URL}/spaces/availability/grid"
LIBCAL_TIMEZONE = ZoneInfo("America/New_York")
REFRESH_INTERVAL = timedelta(minutes=15)


def fetch_location_slots(lid, target_dt=None):
    """Fetch slot availability from UVA LibCal for a given location ID (lid)."""
    now_local = (target_dt or timezone.now()).astimezone(LIBCAL_TIMEZONE)
    start_str = now_local.strftime("%Y-%m-%d")
    end_str = (now_local + timedelta(days=1)).strftime("%Y-%m-%d")

    response = requests.post(
        LIBCAL_GRID_URL,
        headers={
            "Referer": f"{LIBCAL_BASE_URL}/spaces?lid={lid}",
            "X-Requested-With": "XMLHttpRequest",
            "User-Agent": "UVA-LibrarySpaceFinder/1.0",
        },
        data={
            "lid": lid,
            "gid": 0,
            "eid": -1,
            "seat": 0,
            "seatId": 0,
            "zone": 0,
            "start": start_str,
            "end": end_str,
            "pageIndex": 0,
            "pageSize": 100,
        },
        timeout=10,
    )
    response.raise_for_status()
    return response.json().get("slots", [])


def compute_space_status(slots, eid, now=None):
    """Determine if a space (eid) is AVAILABLE, OCCUPIED, or UNKNOWN right now."""
    now_local = (now or timezone.now()).astimezone(LIBCAL_TIMEZONE).replace(tzinfo=None)
    item_slots = [s for s in slots if s.get("itemId") == eid]
    if not item_slots:
        return Space.AvailabilityStatus.UNKNOWN

    for slot in item_slots:
        try:
            start = datetime.strptime(slot["start"], "%Y-%m-%d %H:%M:%S")
            end = datetime.strptime(slot["end"], "%Y-%m-%d %H:%M:%S")
        except (KeyError, ValueError):
            continue
        if start <= now_local < end:
            if slot.get("className"):
                return Space.AvailabilityStatus.OCCUPIED
            return Space.AvailabilityStatus.AVAILABLE

    return Space.AvailabilityStatus.UNKNOWN


def refresh_libcal_availability(now=None):
    """Scrape UVA LibCal for all linked spaces and update their availability_status."""
    now = now or timezone.now()
    spaces = list(
        Space.objects.filter(
            libcal_eid__isnull=False, libcal_lid__isnull=False
        )
    )
    if not spaces:
        return 0

    lids = sorted({space.libcal_lid for space in spaces})
    slots_by_lid = {}
    for lid in lids:
        try:
            slots_by_lid[lid] = fetch_location_slots(lid, target_dt=now)
        except Exception:
            slots_by_lid[lid] = None

    updated = 0
    for space in spaces:
        slots = slots_by_lid.get(space.libcal_lid)
        if slots is None:
            continue
        space.availability_status = compute_space_status(
            slots, space.libcal_eid, now=now
        )
        space.availability_updated_at = now
        space.save(
            update_fields=["availability_status", "availability_updated_at"]
        )
        updated += 1

    return updated


def refresh_if_stale(now=None):
    """Refresh availability if the newest update is older than 15 minutes."""
    now = now or timezone.now()
    latest = (
        Space.objects.filter(libcal_eid__isnull=False)
        .order_by("-availability_updated_at")
        .values_list("availability_updated_at", flat=True)
        .first()
    )
    if latest is None or (now - latest) >= REFRESH_INTERVAL:
        return refresh_libcal_availability(now=now)
    return 0
