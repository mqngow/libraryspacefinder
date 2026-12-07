# Source / AI Citation
# Description: Profile page, picture upload, verification status display, and self-service account deletion
# AI Use: Updated with Google Antigravity (Gemini) on 2026-12-07.
#   Prompt: "Add a self-service Delete Account endpoint on the profile page and pass admin verification status to the template."

from django.contrib import messages
from django.contrib.auth import logout
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render
from django.views.decorators.http import require_POST

from .forms import ProfilePictureForm
from .models import Profile, is_verified_user


def _render_profile(request, profile, picture_form=None):
    return render(
        request,
        "accounts/profile.html",
        {
            "profile": profile,
            "picture_form": picture_form or ProfilePictureForm(),
            "is_verified": is_verified_user(request.user),
            "karma_awards": request.user.karma_awards.select_related("library")[:8],
        },
    )


@login_required
def profile(request):
    return _render_profile(request, Profile.for_user(request.user))


@login_required
@require_POST
def profile_picture_upload(request):
    """Upload a profile picture, or replace the current one."""
    profile = Profile.for_user(request.user)
    old_picture = profile.picture.name

    form = ProfilePictureForm(request.POST, request.FILES, instance=profile)
    if form.is_valid():
        form.save()
        # Remove the replaced picture from storage (S3 or local) so it is not orphaned.
        if old_picture and old_picture != profile.picture.name:
            profile.picture.storage.delete(old_picture)
            messages.success(request, "Profile picture changed.")
        else:
            messages.success(request, "Profile picture uploaded.")
        return redirect("profile")

    # Re-read the profile so the page keeps showing the current picture.
    return _render_profile(request, Profile.for_user(request.user), picture_form=form)


@login_required
@require_POST
def profile_delete(request):
    """Allow a user to permanently delete their own account and uploaded picture."""
    user = request.user
    profile = Profile.objects.filter(user=user).first()
    if profile and profile.picture:
        profile.picture.delete(save=False)
    logout(request)
    user.delete()
    messages.success(request, "Your account has been deleted.")
    return redirect("home")
