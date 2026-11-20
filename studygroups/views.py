from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from accounts.models import is_uva_verified
from spaces.models import display_name

from .forms import StudyGroupForm, StudySessionForm
from .models import StudyGroup, StudySession, normalize_course_code


def _course_query_filter(term, text_fields=()):
    query = Q(course_code__icontains=term) | Q(course_name__icontains=term)
    normalized = normalize_course_code(term)
    if normalized:
        query |= Q(course_code__icontains=normalized)
    for field in text_fields:
        query |= Q(**{f"{field}__icontains": term})
    return query


def _render_group_list(request, group_form=None, session_form=None):
    q = request.GET.get("q", "").strip()
    course = request.GET.get("course", "").strip()
    session_type = request.GET.get("session_type", "").strip()
    if session_type not in StudySession.SessionType.values:
        session_type = ""

    groups = StudyGroup.objects.select_related("creator", "conversation").annotate(
        member_count=Count("members", distinct=True)
    )
    if course:
        groups = groups.filter(_course_query_filter(course))
    if q:
        groups = groups.filter(
            _course_query_filter(q, text_fields=("name", "description"))
        )

    now = timezone.now()
    sessions = (
        StudySession.objects.filter(starts_at__gte=now)
        .select_related("host", "group", "space__library")
        .annotate(attendee_count=Count("attendees", distinct=True))
    )
    if course:
        sessions = sessions.filter(_course_query_filter(course))
    if q:
        sessions = sessions.filter(
            _course_query_filter(q, text_fields=("title", "description"))
        )
    if session_type:
        sessions = sessions.filter(session_type=session_type)

    if request.user.is_authenticated:
        member_group_ids = set(request.user.study_groups.values_list("pk", flat=True))
        rsvped_session_ids = set(
            request.user.rsvped_study_sessions.values_list("pk", flat=True)
        )
        my_upcoming_sessions = list(
            request.user.rsvped_study_sessions.filter(starts_at__gte=now)
            .select_related("host", "group", "space__library")
            .order_by("starts_at", "pk")
        )
    else:
        member_group_ids = set()
        rsvped_session_ids = set()
        my_upcoming_sessions = []

    return render(
        request,
        "studygroups/group_list.html",
        {
            "groups": groups,
            "sessions": sessions,
            "query": q,
            "course_filter": course,
            "session_type": session_type,
            "session_types": StudySession.SessionType.choices,
            "member_group_ids": member_group_ids,
            "rsvped_session_ids": rsvped_session_ids,
            "my_upcoming_sessions": my_upcoming_sessions,
            "group_form": group_form or StudyGroupForm(),
            "session_form": session_form or StudySessionForm(),
        },
    )


def group_list(request):
    """Browse and search course-specific study groups and sessions."""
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


def _render_group_detail(request, group, session_form=None):
    members = [
        {
            "user": u,
            "label": display_name(u),
            "verified": is_uva_verified(u),
        }
        for u in group.members.all()
    ]
    group_sessions = list(
        group.sessions.select_related("host", "space__library").annotate(
            attendee_count=Count("attendees", distinct=True)
        )
    )
    rsvped_session_ids = (
        set(request.user.rsvped_study_sessions.values_list("pk", flat=True))
        if request.user.is_authenticated
        else set()
    )
    return render(
        request,
        "studygroups/group_detail.html",
        {
            "group": group,
            "members": members,
            "is_member": group.is_member(request.user),
            "group_sessions": group_sessions,
            "rsvped_session_ids": rsvped_session_ids,
            "session_form": session_form or StudySessionForm(group=group),
        },
    )


def group_detail(request, pk):
    group = get_object_or_404(
        StudyGroup.objects.select_related("creator", "conversation").prefetch_related(
            "members__emailaddress_set"
        ),
        pk=pk,
    )
    return _render_group_detail(request, group)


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


@login_required
@require_POST
def session_create(request):
    form = StudySessionForm(request.POST)
    if form.is_valid():
        session = form.save(commit=False)
        session.host = request.user
        session.save()
        session.attendees.add(request.user)
        messages.success(request, f"Posted study session {session.title}.")
        return redirect("study_group_list")
    return _render_group_list(request, session_form=form)


@login_required
@require_POST
def group_session_create(request, pk):
    group = get_object_or_404(
        StudyGroup.objects.select_related("creator", "conversation").prefetch_related(
            "members__emailaddress_set"
        ),
        pk=pk,
    )
    if not group.is_member(request.user):
        return render(request, "spaces/forbidden.html", status=403)

    form = StudySessionForm(request.POST, group=group)
    if form.is_valid():
        session = form.save(commit=False)
        session.group = group
        session.host = request.user
        session.save()
        session.attendees.add(request.user)
        messages.success(request, f"Posted group session {session.title}.")
        return redirect("study_group_detail", pk=group.pk)
    return _render_group_detail(request, group, session_form=form)


@login_required
@require_POST
def session_rsvp(request, pk):
    session = get_object_or_404(StudySession, pk=pk)
    if session.has_rsvp(request.user):
        session.attendees.remove(request.user)
        messages.success(request, f"Cancelled RSVP for {session.title}.")
    else:
        session.attendees.add(request.user)
        messages.success(request, f"RSVP'd to {session.title}.")

    next_url = request.POST.get("next", "")
    if next_url.startswith("/study-groups/"):
        return redirect(next_url)
    return redirect("study_group_list")
