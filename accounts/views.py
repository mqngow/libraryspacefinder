# Create your views here.

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render
from django.views.decorators.http import require_POST

from .forms import ProfilePictureForm
from .models import Profile


def _render_profile(request, profile, picture_form=None):
    return render(
        request,
        "accounts/profile.html",
        {
            "profile": profile,
            "picture_form": picture_form or ProfilePictureForm(),
        },
    )


@login_required
def profile(request):
    return _render_profile(request, Profile.for_user(request.user))


@login_required
@require_POST
def profile_picture_upload(request):
    profile = Profile.for_user(request.user)
    if profile.picture:
        messages.error(request, "You already have a profile picture.")
        return redirect("profile")

    form = ProfilePictureForm(request.POST, request.FILES, instance=profile)
    if form.is_valid():
        form.save()
        messages.success(request, "Profile picture uploaded.")
        return redirect("profile")
    return _render_profile(request, profile, picture_form=form)
