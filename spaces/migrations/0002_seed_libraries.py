from django.db import migrations

# Not an exhaustive directory. Each space below is limited to a name, floor,
# and capacity published by the UVA Library. Rooms with conflicting capacities,
# and open areas with no published seat count, are left out.
LIBRARIES = [
    (
        "Clemons Library",
        "164 McCormick Road, Charlottesville, VA 22903",
        [
            (
                "Clemons 220",
                "study_room",
                "2",
                10,
                "Glass-walled meeting room in the Georges Student Center. "
                "Weekday hours are prioritized for advising offices. Students "
                "can reserve it from 6 p.m. to 2 a.m. and outside weekday hours.",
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
            ),
        ],
    ),
    (
        "Edgar Shannon Library",
        "160 McCormick Road, Charlottesville, VA 22904",
        [
            (
                "318 G",
                "study_room",
                "3",
                6,
                "Third-floor group study room with a conference table, a large "
                "display, and video conferencing equipment that requires a laptop.",
            ),
            (
                "318 H",
                "study_room",
                "3",
                6,
                "Third-floor group study room with a conference table, a large "
                "display, and video conferencing equipment that requires a laptop.",
            ),
            (
                "318 I",
                "study_room",
                "3",
                6,
                "Third-floor group study room with a conference table, a large "
                "display, and video conferencing equipment that requires a laptop.",
            ),
            (
                "Shannon 321 (Taylor Room)",
                "study_room",
                "3",
                14,
                "Third-floor room in the west corridor with movable tables and a "
                "large display that requires a laptop. Reserved for staff from "
                "8 a.m. to 5 p.m. on weekdays.",
            ),
            (
                "134 Conference Room",
                "study_room",
                "1",
                14,
                "First-floor conference room with a conference table, a large "
                "display, and video conferencing equipment that requires a laptop. "
                "Reserved for staff from 8 a.m. to 5 p.m. on weekdays.",
            ),
        ],
    ),
    (
        "Charles L. Brown Science & Engineering Library",
        "Clark Hall, 291 McCormick Road, Charlottesville, VA 22903",
        [
            (
                "Brown 148",
                "study_room",
                "Main floor",
                20,
                "Main-floor room at the east end with a conference table, a large "
                "display, video conferencing equipment, and mobile whiteboards. "
                "Used for staff meetings on weekdays until 5 p.m. After 5 p.m. "
                "and on weekends it is available to students, staff, and faculty.",
            ),
            (
                "Brown 155",
                "study_room",
                "Main floor",
                10,
                "Main-floor group study room at the west end with a whiteboard "
                "and a computer monitor.",
            ),
        ],
    ),
    (
        "Music Library",
        "Old Cabell Hall",
        [
            (
                "L016",
                "study_room",
                "1",
                4,
                "Semi-private group study room on the main floor with a small "
                "table and chairs.",
            ),
        ],
    ),
]

# Names from the earlier sample data, so reversing this migration removes those too.
REMOVED_NAMES = [
    "Clark Library",
    "Shannon Library",
    "Brown Science and Engineering Library",
]


def seed_libraries(apps, schema_editor):
    Library = apps.get_model("spaces", "Library")
    Space = apps.get_model("spaces", "Space")
    for name, location, spaces in LIBRARIES:
        library, _created = Library.objects.get_or_create(
            name=name,
            defaults={"location": location},
        )
        library.location = location
        library.save(update_fields=["location"])
        for space_name, space_type, floor, capacity, description in spaces:
            space, _created = Space.objects.get_or_create(
                library=library,
                name=space_name,
                defaults={
                    "space_type": space_type,
                    "floor": floor,
                    "capacity": capacity,
                    "description": description,
                },
            )
            space.space_type = space_type
            space.floor = floor
            space.capacity = capacity
            space.description = description
            space.save()


def unseed_libraries(apps, schema_editor):
    Library = apps.get_model("spaces", "Library")
    names = [name for name, _location, _spaces in LIBRARIES] + REMOVED_NAMES
    Library.objects.filter(name__in=names).delete()


class Migration(migrations.Migration):

    dependencies = [
        ("spaces", "0001_initial"),
    ]

    operations = [
        migrations.RunPython(seed_libraries, unseed_libraries),
    ]
