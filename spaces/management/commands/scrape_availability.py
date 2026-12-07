# Source / AI Citation
# Description: Django management command to refresh live UVA LibCal availability statuses
# AI Use: Generated with Google Antigravity (Gemini) on 2026-11-07.
#   Prompt: "Add a Django management command to manually run the UVA LibCal availability scraper."

from django.core.management.base import BaseCommand

from spaces.scraper import refresh_libcal_availability


class Command(BaseCommand):
    help = "Scrape UVA LibCal and update live availability statuses for reservable library spaces."

    def handle(self, *args, **options):
        updated = refresh_libcal_availability()
        self.stdout.write(
            self.style.SUCCESS(f"Updated availability for {updated} space(s).")
        )

