from django.contrib.auth.decorators import login_required
from django.db.models import Q
from django.http import HttpResponseBadRequest
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from .forms import SpaceForm
from .models import Space


def library_manager_required(view):
    """Staff accounts are library managers and may change spaces."""

    @login_required
    def wrapper(request, *args, **kwargs):
        if not request.user.is_staff:
            return render(request, "spaces/forbidden.html", status=403)
        return view(request, *args, **kwargs)

    return wrapper


def space_list(request):
    query = request.GET.get("q", "").strip()
    space_type = request.GET.get("type", "").strip()
    spaces = Space.objects.select_related("library")

    if query:
        spaces = spaces.filter(
            Q(name__icontains=query)
            | Q(description__icontains=query)
            | Q(floor__icontains=query)
            | Q(library__name__icontains=query)
            | Q(library__location__icontains=query)
        )

    if space_type in Space.SpaceType.values:
        spaces = spaces.filter(space_type=space_type)
    else:
        space_type = ""

    return render(
        request,
        "spaces/space_list.html",
        {
            "spaces": spaces,
            "query": query,
            "space_type": space_type,
            "space_types": Space.SpaceType.choices,
        },
    )


@library_manager_required
def space_manage(request):
    spaces = Space.objects.select_related("library")
    return render(
        request,
        "spaces/manage.html",
        {"spaces": spaces, "closure_reasons": Space.ClosureReason.choices},
    )


@library_manager_required
def space_create(request):
    if request.method == "POST":
        form = SpaceForm(request.POST)
        if form.is_valid():
            form.save()
            return redirect("space_manage")
    else:
        form = SpaceForm()
    return render(
        request,
        "spaces/space_form.html",
        {"form": form, "heading": "Add a space"},
    )


@library_manager_required
def space_edit(request, pk):
    space = get_object_or_404(Space, pk=pk)
    if request.method == "POST":
        form = SpaceForm(request.POST, instance=space)
        if form.is_valid():
            form.save()
            return redirect("space_manage")
    else:
        form = SpaceForm(instance=space)
    return render(
        request,
        "spaces/space_form.html",
        {"form": form, "heading": "Edit space", "space": space},
    )


@library_manager_required
def space_delete(request, pk):
    space = get_object_or_404(Space, pk=pk)
    if request.method == "POST":
        space.delete()
        return redirect("space_manage")
    return render(request, "spaces/space_confirm_delete.html", {"space": space})


@require_POST
@library_manager_required
def floor_closure(request, pk):
    """Close or reopen every space on the same library floor as this space."""
    space = get_object_or_404(Space, pk=pk)
    reason = request.POST.get("closure_reason", "")
    if reason and reason not in Space.ClosureReason.values:
        return HttpResponseBadRequest("Unknown closure reason.")
    Space.objects.filter(library=space.library, floor=space.floor).update(
        is_closed=bool(reason),
        closure_reason=reason,
    )
    return redirect("space_manage")
