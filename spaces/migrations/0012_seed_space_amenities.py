# Source / AI Citation
# Description: Data migration populating outlets, whiteboard, natural light, and quiet zone flags for all 40 seeded UVA library spaces
# Source: Derived from UVA Library LibCal space pages (https://cal.lib.virginia.edu/space/<eid>) and library building maps
# AI Use: Generated with Google Antigravity (Gemini) on 2026-12-07.
#   Prompt: "Populate outlets, whiteboard, natural light, and quiet zone amenities for all 40 seeded UVA library spaces from UVA LibCal details."

from django.db import migrations


# (library_name, space_name): (has_outlets, has_whiteboard, has_natural_light, is_quiet)
SPACE_AMENITIES = {
    ("Charles L. Brown Science & Engineering Library", "Brown 145 - Sensory Room"): (False, False, False, True),
    ("Charles L. Brown Science & Engineering Library", "Brown 147"): (True, True, True, False),
    ("Charles L. Brown Science & Engineering Library", "Brown 148"): (True, True, True, False),
    ("Charles L. Brown Science & Engineering Library", "Brown 155"): (True, True, True, False),
    ("Charles L. Brown Science & Engineering Library", "Brown 156"): (True, True, True, False),
    ("Charles L. Brown Science & Engineering Library", "Brown G-046"): (True, True, False, True),
    ("Charles L. Brown Science & Engineering Library", "Table A"): (True, True, True, False),
    ("Charles L. Brown Science & Engineering Library", "Table B"): (True, True, True, False),
    ("Clemons Library", "Clemons 112"): (True, True, False, True),
    ("Clemons Library", "Clemons 202"): (True, True, True, False),
    ("Clemons Library", "Clemons 203"): (True, True, True, False),
    ("Clemons Library", "Clemons 204"): (True, True, True, False),
    ("Clemons Library", "Clemons 220"): (True, True, False, False),
    ("Clemons Library", "Clemons 221"): (True, True, False, False),
    ("Clemons Library", "Clemons 222"): (True, True, False, False),
    ("Clemons Library", "Clemons 224"): (True, True, False, False),
    ("Clemons Library", "Clemons 226"): (True, False, False, False),
    ("Clemons Library", "Clemons 227"): (True, True, False, False),
    ("Clemons Library", "Clemons 230"): (True, True, False, False),
    ("Clemons Library", "Clemons 234"): (True, False, False, False),
    ("Clemons Library", "Clemons 237"): (True, True, False, False),
    ("Clemons Library", "Clemons 238"): (True, True, False, False),
    ("Clemons Library", "Clemons 241"): (True, True, False, False),
    ("Clemons Library", "Clemons 245"): (True, True, False, False),
    ("Edgar Shannon Library", "134 Conference Room"): (True, False, False, True),
    ("Edgar Shannon Library", "308K (Consultation Room)"): (True, True, True, True),
    ("Edgar Shannon Library", "318 C"): (True, True, True, False),
    ("Edgar Shannon Library", "318 D"): (True, True, True, False),
    ("Edgar Shannon Library", "318 F"): (True, True, True, False),
    ("Edgar Shannon Library", "318 G"): (True, True, True, False),
    ("Edgar Shannon Library", "318 H"): (True, True, True, False),
    ("Edgar Shannon Library", "318 I"): (True, True, True, False),
    ("Edgar Shannon Library", "318 K"): (True, True, True, False),
    ("Edgar Shannon Library", "318 L"): (True, True, True, False),
    ("Edgar Shannon Library", "Shannon 321 (Taylor Room)"): (True, True, True, False),
    ("Fine Arts Library", "Fine Arts Conference Room"): (True, False, True, False),
    ("Fine Arts Library", "Fine Arts Materials Collection"): (True, False, True, True),
    ("Fine Arts Library", "Fine Arts R Lab"): (True, True, True, False),
    ("Music Library", "L013"): (True, True, False, False),
    ("Music Library", "L016"): (False, True, False, False),
}


def apply_amenities(apps, schema_editor):
    Space = apps.get_model("spaces", "Space")
    for (library_name, space_name), flags in SPACE_AMENITIES.items():
        has_outlets, has_whiteboard, has_natural_light, is_quiet = flags
        Space.objects.filter(
            library__name=library_name,
            name=space_name,
        ).update(
            has_outlets=has_outlets,
            has_whiteboard=has_whiteboard,
            has_natural_light=has_natural_light,
            is_quiet=is_quiet,
        )


def clear_amenities(apps, schema_editor):
    Space = apps.get_model("spaces", "Space")
    for library_name, space_name in SPACE_AMENITIES:
        Space.objects.filter(
            library__name=library_name,
            name=space_name,
        ).update(
            has_outlets=False,
            has_whiteboard=False,
            has_natural_light=False,
            is_quiet=False,
        )


class Migration(migrations.Migration):
    dependencies = [
        ("spaces", "0011_conditionreport_status"),
    ]

    operations = [
        migrations.RunPython(apply_amenities, reverse_code=clear_amenities),
    ]
