from django.conf import settings

from .karma import leaderboard, summary


def karma(request):
    # The admin pages do not show the nav menu, so they skip the lookup.
    if request.path.startswith("/admin/"):
        return {"karma": None, "leaderboard": []}
    user = getattr(request, "user", None)
    if user is None or not user.is_authenticated:
        karma_summary = None
    else:
        karma_summary = summary(user)
    return {"karma": karma_summary, "leaderboard": leaderboard()}


def site_verification(request):
    return {
        "google_site_verification": getattr(
            settings, "GOOGLE_SITE_VERIFICATION", ""
        )
    }
