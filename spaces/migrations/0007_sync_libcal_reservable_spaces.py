from django.db import migrations

# All reservable spaces published on UVA LibCal (https://cal.lib.virginia.edu/spaces?lid=1076
# and all UVA Library locations in the LibCal directory).
# Each entry is (name, space_type, floor, capacity, description, libcal_eid, libcal_lid).
LIBCAL_BASE = "https://cal.lib.virginia.edu"

RESERVABLE_LIBRARIES = [
    (
        "Edgar Shannon Library",
        "160 McCormick Road, Charlottesville, VA 22904",
        [
            (
                "134 Conference Room",
                "study_room",
                "1",
                14,
                "First-floor conference room with a conference table, a large "
                "display, and video conferencing equipment that requires a laptop. "
                "Reserved for staff from 8 a.m. to 5 p.m. on weekdays.",
                169211,
                1076,
            ),
            (
                "318 C",
                "study_room",
                "3",
                6,
                "Third-floor group study room with a conference table, a large "
                "display, and video conferencing equipment that requires a laptop.",
                168175,
                1076,
            ),
            (
                "318 D",
                "study_room",
                "3",
                6,
                "Third-floor group study room with a conference table, a large "
                "display, and video conferencing equipment that requires a laptop.",
                168177,
                1076,
            ),
            (
                "318 F",
                "study_room",
                "3",
                6,
                "Third-floor group study room with a conference table, a large "
                "display, and video conferencing equipment that requires a laptop.",
                168179,
                1076,
            ),
            (
                "318 G",
                "study_room",
                "3",
                6,
                "Third-floor group study room with a conference table, a large "
                "display, and video conferencing equipment that requires a laptop.",
                168181,
                1076,
            ),
            (
                "318 H",
                "study_room",
                "3",
                6,
                "Third-floor group study room with a conference table, a large "
                "display, and video conferencing equipment that requires a laptop.",
                168182,
                1076,
            ),
            (
                "318 I",
                "study_room",
                "3",
                6,
                "Third-floor group study room with a conference table, a large "
                "display, and video conferencing equipment that requires a laptop.",
                168183,
                1076,
            ),
            (
                "318 K",
                "study_room",
                "3",
                6,
                "Third-floor group study room with a conference table, a large "
                "display, and video conferencing equipment that requires a laptop.",
                168185,
                1076,
            ),
            (
                "318 L",
                "study_room",
                "3",
                6,
                "Third-floor group study room with a conference table, a large "
                "display, and video conferencing equipment that requires a laptop.",
                168186,
                1076,
            ),
            (
                "Shannon 321 (Taylor Room)",
                "study_room",
                "3",
                14,
                "Third-floor room in the west corridor with movable tables and a "
                "large display that requires a laptop. Reserved for staff from "
                "8 a.m. to 5 p.m. on weekdays.",
                216543,
                1076,
            ),
            (
                "308K (Consultation Room)",
                "study_room",
                "3",
                4,
                "Scholars' Lab consultation and study room in Shannon 308.",
                171513,
                14313,
            ),
        ],
    ),
    (
        "Clemons Library",
        "164 McCormick Road, Charlottesville, VA 22903",
        [
            (
                "Clemons 112",
                "study_room",
                "1",
                6,
                "First-floor group study room in Clemons Library.",
                185894,
                1079,
            ),
            (
                "Clemons 202",
                "study_room",
                "2",
                12,
                "Second-floor conference room in the Georges Student Center.",
                15080,
                2172,
            ),
            (
                "Clemons 203",
                "study_room",
                "2",
                12,
                "Second-floor conference room in the Georges Student Center.",
                15082,
                2172,
            ),
            (
                "Clemons 204",
                "study_room",
                "2",
                24,
                "Large second-floor conference room in the Georges Student Center.",
                15084,
                2172,
            ),
            (
                "Clemons 220",
                "study_room",
                "2",
                10,
                "Glass-walled meeting room in the Georges Student Center. "
                "Weekday hours are prioritized for advising offices. Students "
                "can reserve it from 6 p.m. to 2 a.m. and outside weekday hours.",
                19357,
                2172,
            ),
            (
                "Clemons 221",
                "study_room",
                "2",
                5,
                "Group study room in the Georges Student Center.",
                15065,
                2172,
            ),
            (
                "Clemons 222",
                "study_room",
                "2",
                5,
                "Glass-walled meeting room in the Georges Student Center with "
                "two whiteboards and a monitor. Weekday hours are prioritized "
                "for advising offices. Students can reserve it from 6 p.m. to "
                "2 a.m. and outside weekday hours.",
                15066,
                2172,
            ),
            (
                "Clemons 224",
                "study_room",
                "2",
                5,
                "Group study room in the Georges Student Center.",
                15067,
                2172,
            ),
            (
                "Clemons 226",
                "study_room",
                "2",
                4,
                "Group study room in the Georges Student Center.",
                15068,
                2172,
            ),
            (
                "Clemons 227",
                "study_room",
                "2",
                5,
                "Group study room in the Georges Student Center.",
                15069,
                2172,
            ),
            (
                "Clemons 230",
                "study_room",
                "2",
                5,
                "Group study room in the Georges Student Center.",
                15070,
                2172,
            ),
            (
                "Clemons 234",
                "study_room",
                "2",
                3,
                "Group study room in the Georges Student Center.",
                15071,
                2172,
            ),
            (
                "Clemons 237",
                "study_room",
                "2",
                5,
                "Group study room in the Georges Student Center.",
                15073,
                2172,
            ),
            (
                "Clemons 238",
                "study_room",
                "2",
                5,
                "Group study room in the Georges Student Center.",
                15075,
                2172,
            ),
            (
                "Clemons 241",
                "study_room",
                "2",
                6,
                "Group study room in the Georges Student Center.",
                15077,
                2172,
            ),
            (
                "Clemons 245",
                "study_room",
                "2",
                6,
                "Group study room in the Georges Student Center.",
                15078,
                2172,
            ),
        ],
    ),
    (
        "Charles L. Brown Science & Engineering Library",
        "Clark Hall, 291 McCormick Road, Charlottesville, VA 22903",
        [
            (
                "Brown 145 - Sensory Room",
                "study_room",
                "Main floor",
                4,
                "Sensory-friendly study room on the main floor of Brown Library.",
                158145,
                1411,
            ),
            (
                "Brown 147",
                "study_room",
                "Main floor",
                6,
                "Main-floor group study room in Brown Library.",
                8403,
                1411,
            ),
            (
                "Brown 148",
                "study_room",
                "Main floor",
                20,
                "Main-floor room at the east end with a conference table, a large "
                "display, video conferencing equipment, and mobile whiteboards. "
                "Used for staff meetings on weekdays until 5 p.m. After 5 p.m. "
                "and on weekends it is available to students, staff, and faculty.",
                8402,
                1411,
            ),
            (
                "Brown 155",
                "study_room",
                "Main floor",
                10,
                "Main-floor group study room at the west end with a whiteboard "
                "and a computer monitor.",
                8405,
                1411,
            ),
            (
                "Brown 156",
                "study_room",
                "Main floor",
                14,
                "Main-floor group study room in Brown Library.",
                8406,
                1411,
            ),
            (
                "Brown G-046",
                "study_room",
                "Ground floor",
                6,
                "Ground-floor group study room in Brown Library.",
                8407,
                1411,
            ),
            (
                "Table A",
                "open_seating",
                "Main floor",
                6,
                "Reservable group study table in Brown Library.",
                31372,
                1411,
            ),
            (
                "Table B",
                "open_seating",
                "Main floor",
                6,
                "Reservable group study table in Brown Library.",
                31376,
                1411,
            ),
        ],
    ),
    (
        "Fine Arts Library",
        "Campbell Hall, Charlottesville, VA 22903",
        [
            (
                "Fine Arts Conference Room",
                "study_room",
                "Main floor",
                8,
                "Reservable conference and group study room in the Fine Arts Library.",
                8388,
                1412,
            ),
            (
                "Fine Arts Materials Collection",
                "study_room",
                "Main floor",
                8,
                "Reservable study space in the Fine Arts Materials Collection.",
                8389,
                1412,
            ),
            (
                "Fine Arts R Lab",
                "computer_lab",
                "Main floor",
                24,
                "Mediated computer lab and collaborative space in the Fine Arts Library.",
                8473,
                1412,
            ),
        ],
    ),
    (
        "Music Library",
        "Old Cabell Hall",
        [
            (
                "L013",
                "study_room",
                "1",
                10,
                "Semi-private study space in the Music Library.",
                8447,
                263,
            ),
            (
                "L016",
                "study_room",
                "1",
                4,
                "Semi-private group study room on the main floor with a small "
                "table and chairs.",
                158147,
                263,
            ),
        ],
    ),
]


def sync_reservable_spaces(apps, schema_editor):
    Library = apps.get_model("spaces", "Library")
    Space = apps.get_model("spaces", "Space")

    valid_eids = set()
    for lib_name, location, spaces in RESERVABLE_LIBRARIES:
        library, _ = Library.objects.get_or_create(
            name=lib_name,
            defaults={"location": location},
        )
        library.location = location
        library.save(update_fields=["location"])

        for (
            space_name,
            space_type,
            floor,
            capacity,
            description,
            eid,
            lid,
        ) in spaces:
            valid_eids.add(eid)
            reservation_url = f"{LIBCAL_BASE}/space/{eid}"
            space, _ = Space.objects.get_or_create(
                library=library,
                name=space_name,
                defaults={
                    "space_type": space_type,
                    "floor": floor,
                    "capacity": capacity,
                    "description": description,
                    "libcal_eid": eid,
                    "libcal_lid": lid,
                    "reservation_url": reservation_url,
                },
            )
            space.space_type = space_type
            space.floor = floor
            space.capacity = capacity
            space.description = description
            space.libcal_eid = eid
            space.libcal_lid = lid
            space.reservation_url = reservation_url
            space.save()

    # Remove any seeded spaces that are not reservable on LibCal.
    Space.objects.filter(libcal_eid__isnull=True).delete()
    Space.objects.exclude(libcal_eid__in=valid_eids).delete()


def unsync_reservable_spaces(apps, schema_editor):
    Space = apps.get_model("spaces", "Space")
    Space.objects.filter(libcal_eid__isnull=False).update(
        libcal_eid=None,
        libcal_lid=None,
        reservation_url="",
    )


class Migration(migrations.Migration):

    dependencies = [
        ("spaces", "0006_libcal_fields"),
    ]

    operations = [
        migrations.RunPython(sync_reservable_spaces, unsync_reservable_spaces),
    ]

