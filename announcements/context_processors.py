from .models import Announcement

# How many of the newest published announcements the banner shows.
BANNER_LIMIT = 5


def announcements(request):
    # The queryset is lazy: pages that never show the banner, such as the
    # admin, never run the query.
    return {
        "announcements": Announcement.objects.filter(is_published=True)[:BANNER_LIMIT]
    }
