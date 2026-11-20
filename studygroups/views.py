from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from accounts.models import is_uva_verified
from spaces.models import display_name

from .forms import StudyGroupForm
from .models import StudyGroup, normalize_course_code


def _course_query_filter(term, include_group_fields=False):
    query = Q(course_code__icontains=term) | Q(course_name__icontains=term)
    normalized = normalize_course_code(term)
    if normalized:
        query |= Q(course_code__icontains=normalized)
    if include_group_fields:
        query |= Q(name__icontains=term) | Q(description__icontains=term)
    return query


def _render_group_list(request, group_form=None):
    q = request.GET.get("q", "").strip()
    course = request.GET.get("course", "").strip()

    groups = StudyGroup.objects.select_related("creator", "conversation").annotate(
        member_count=Count("members", distinct=True)
    )
    if course:
        groups = groups.filter(_course_query_filter(course))
    if q:
        groups = groups.filter(_course_query_filter(q, include_group_fields=True))

    member_group_ids = (
        set(request.user.study_groups.values_list("pk", flat=True))
        if request.user.is_authenticated
        else set()
    )

    return render(
        request,
        "studygroups/group_list.html",
        {
            "groups": groups,
            "query": q,
            "course_filter": course,
            "member_group_ids": member_group_ids,
            "group_form": group_form or StudyGroupForm(),
        },
    )


def group_list(request):
    """Browse and search course-specific study groups."""
    return _render_group_list(request)


@login_required
@require_POST
def group_create(request):
    form = StudyGroupForm(request.POST)
    if form.is_valid():
        group = form.save(commit=False)
        group.creator = request.user
        group.save()
        group.ensure_conversation()
        group.add_member(request.user)
        messages.success(request, f"Created study group {group.name}.")
        return redirect("study_group_detail", pk=group.pk)
    return _render_group_list(request, group_form=form)


def group_detail(request, pk):
    group = get_object_or_404(
        StudyGroup.objects.select_related("creator", "conversation").prefetch_related(
            "members__emailaddress_set"
        ),
        pk=pk,
    )
    members = [
        {
            "user": u,
            "label": display_name(u),
            "verified": is_uva_verified(u),
        }
        for u in group.members.all()
    ]
    return render(
        request,
        "studygroups/group_detail.html",
        {
            "group": group,
            "members": members,
            "is_member": group.is_member(request.user),
        },
    )


@login_required
@require_POST
def group_join(request, pk):
    group = get_object_or_404(StudyGroup, pk=pk)
    group.ensure_conversation()
    group.add_member(request.user)
    messages.success(request, f"Joined {group.name}.")
    return redirect("study_group_detail", pk=group.pk)


@login_required
@require_POST
def group_leave(request, pk):
    group = get_object_or_404(StudyGroup, pk=pk)
    group.remove_member(request.user)
    messages.success(request, f"Left {group.name}.")
    return redirect("study_group_list")
