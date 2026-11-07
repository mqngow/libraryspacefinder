from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import requests
from django.utils import timezone

from .models import Space

LIBCAL_BASE_URL = "https://cal.lib.virginia.edu"
LIBCAL_GRID_URL = f"{LIBCAL_BASE_URL}/spaces/availability/grid"
LIBCAL_TIMEZONE = ZoneInfo("America/New_York")
REFRESH_INTERVAL = timedelta(minutes=15)


def _format_slot_time(dt):
    """Format a datetime as '6:00 PM'."""
    hour = dt.hour % 12 or 12
    am_pm = "AM" if dt.hour < 12 else "PM"
    return f"{hour}:{dt.minute:02d} {am_pm}"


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


def compute_space_today_availability(slots, eid, now=None):
    """Return (status, earliest_time_label) for a space (eid) for the rest of today."""
    now_local = (now or timezone.now()).astimezone(LIBCAL_TIMEZONE).replace(tzinfo=None)
    today_str = now_local.strftime("%Y-%m-%d")
    item_slots = [s for s in slots if s.get("itemId") == eid]

    open_slots = []
    for slot in item_slots:
        if slot.get("className"):
            continue
        try:
            start = datetime.strptime(slot["start"], "%Y-%m-%d %H:%M:%S")
            end = datetime.strptime(slot["end"], "%Y-%m-%d %H:%M:%S")
        except (KeyError, ValueError):
            continue
        if not slot["start"].startswith(today_str):
            continue
        if end > now_local:
            open_slots.append((start, end))

    if not open_slots:
        return Space.AvailabilityStatus.OCCUPIED, ""

    open_slots.sort(key=lambda pair: pair[0])
    earliest_start, earliest_end = open_slots[0]
    if earliest_start <= now_local < earliest_end:
        return Space.AvailabilityStatus.AVAILABLE, "Now"
    return Space.AvailabilityStatus.AVAILABLE, _format_slot_time(earliest_start)


def compute_space_status(slots, eid, now=None):
    """Determine if a space (eid) is AVAILABLE today or OCCUPIED."""
    status, _ = compute_space_today_availability(slots, eid, now=now)
    return status


def compute_space_at_exact_time(slots, eid, target_dt):
    """Determine if a space (eid) is available at an exact datetime."""
    target_naive = target_dt.astimezone(LIBCAL_TIMEZONE).replace(tzinfo=None)
    for slot in slots:
        if slot.get("itemId") != eid:
            continue
        try:
            start = datetime.strptime(slot["start"], "%Y-%m-%d %H:%M:%S")
            end = datetime.strptime(slot["end"], "%Y-%m-%d %H:%M:%S")
        except (KeyError, ValueError):
            continue
        if start <= target_naive < end:
            if slot.get("className"):
                return Space.AvailabilityStatus.OCCUPIED
            return Space.AvailabilityStatus.AVAILABLE
    return Space.AvailabilityStatus.OCCUPIED


def compute_space_day_status(slots, eid, target_date):
    """Determine if a space has any open slots on target_date (YYYY-MM-DD)."""
    for slot in slots:
        if slot.get("itemId") != eid:
            continue
        if slot.get("start", "").startswith(target_date) and not slot.get("className"):
            return Space.AvailabilityStatus.AVAILABLE
    return Space.AvailabilityStatus.OCCUPIED


def get_available_eids_for_datetime(spaces, date_str, time_str=""):
    """Query LibCal for the given date (and optional HH:MM time) and return the set of available libcal_eids."""
    try:
        parsed_date = datetime.strptime(date_str, "%Y-%m-%d").date()
    except ValueError:
        return None

    target_time = None
    if time_str:
        try:
            target_time = datetime.strptime(time_str, "%H:%M").time()
        except ValueError:
            target_time = None

    target_dt = datetime(
        parsed_date.year,
        parsed_date.month,
        parsed_date.day,
        target_time.hour if target_time else 12,
        target_time.minute if target_time else 0,
        tzinfo=LIBCAL_TIMEZONE,
    )

    lids = sorted({space.libcal_lid for space in spaces if space.libcal_lid})
    slots_by_lid = {}
    for lid in lids:
        try:
            slots_by_lid[lid] = fetch_location_slots(lid, target_dt=target_dt)
        except Exception:
            slots_by_lid[lid] = []

    available_eids = set()
    for space in spaces:
        if not space.libcal_eid or not space.libcal_lid:
            continue
        slots = slots_by_lid.get(space.libcal_lid, [])
        if target_time is not None:
            status = compute_space_at_exact_time(slots, space.libcal_eid, target_dt)
        else:
            status = compute_space_day_status(slots, space.libcal_eid, date_str)
        if status == Space.AvailabilityStatus.AVAILABLE:
            available_eids.add(space.libcal_eid)

    return available_eids


def refresh_libcal_availability(now=None):
    """Scrape UVA LibCal for all linked spaces and update their today availability & earliest time."""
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
        status, earliest_time = compute_space_today_availability(
            slots, space.libcal_eid, now=now
        )
        space.availability_status = status
        space.earliest_available_time = earliest_time
        space.availability_updated_at = now
        space.save(
            update_fields=[
                "availability_status",
                "earliest_available_time",
                "availability_updated_at",
            ]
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
