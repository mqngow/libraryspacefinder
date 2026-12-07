# Source / AI Citation
# Description: Study group CRUD (creator/staff edit & delete), Silent Working filtering, and admin-verified profile lookups
# AI Use: Updated with Google Antigravity (Gemini) on 2026-12-07.
#   Prompt: "Add edit and delete controls for study group creators and staff, and filter study groups/sessions by Silent Working."

from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.db.models import Count, Q
from django.http import HttpResponseBadRequest, HttpResponseForbidden
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from accounts.models import is_verified_user
from spaces.models import display_name

from .forms import StudyGroupForm, StudyPartnerListingForm, StudySessionForm
from .models import (
    StudyGroup,
    StudyInvitation,
    StudyPartnerListing,
    StudySession,
    normalize_course_code,
    send_study_invitation,
)

User = get_user_model()

VALID_LIST_TABS = {"groups", "sessions", "partners", "schedule"}
VALID_DETAIL_TABS = {"sessions", "members"}


def _course_query_filter(term, text_fields=()):
    query = Q(course_code__icontains=term) | Q(course_name__icontains=term)
    normalized = normalize_course_code(term)
    if normalized:
        query |= Q(course_code__icontains=normalized)
    for field in text_fields:
        query |= Q(**{f"{field}__icontains": term})
    return query


def _invite_matching_peers(request, session):
    """Send in-app invitations to classmates looking for study partners in the same course."""
    listings = (
        StudyPartnerListing.objects.filter(
            is_active=True, course_code=session.course_code
        )
        .exclude(user=request.user)
        .select_related("user")
    )
    invited = 0
    seen_user_ids = set()
    for listing in listings:
        if listing.user_id in seen_user_ids:
            continue
        seen_user_ids.add(listing.user_id)
        inv = send_study_invitation(
            sender=request.user,
            recipient=listing.user,
            course_code=session.course_code,
            group=session.group,
            session=session,
        )
        if inv is not None:
            invited += 1
    return invited


def _render_group_list(
    request, group_form=None, session_form=None, partner_form=None, open_modal=""
):
    q = request.GET.get("q", "").strip()
    course = request.GET.get("course", "").strip()
    session_type = request.GET.get("session_type", "").strip()
    silent_only = request.GET.get("silent") in ("1", "on", "true")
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
    if silent_only:
        groups = groups.filter(is_silent_working=True)
    groups = list(groups)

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
    if silent_only:
        sessions = sessions.filter(
            Q(session_type=StudySession.SessionType.SILENT_WORK)
            | Q(group__is_silent_working=True)
        )
    sessions = list(sessions)

    partner_qs = (
        StudyPartnerListing.objects.filter(is_active=True)
        .select_related("user__profile")
    )
    if request.user.is_authenticated:
        partner_qs = partner_qs.exclude(user=request.user)
    if course:
        partner_qs = partner_qs.filter(_course_query_filter(course))
    if q:
        partner_qs = partner_qs.filter(
            _course_query_filter(q, text_fields=("focus",))
        )
    partner_listings = list(partner_qs)
    for listing in partner_listings:
        listing.display_label = display_name(listing.user)
        listing.is_verified = is_verified_user(listing.user)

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
        my_partner_listings = list(
            request.user.partner_listings.filter(is_active=True)
        )
        received_invitations = list(
            request.user.received_study_invitations.select_related(
                "sender", "group", "session", "conversation"
            )
        )
        for inv in received_invitations:
            inv.sender_label = display_name(inv.sender)
        sent_invitations = list(
            request.user.sent_study_invitations.select_related(
                "recipient", "group", "session", "conversation"
            )[:10]
        )
        for inv in sent_invitations:
            inv.recipient_label = display_name(inv.recipient)
        my_groups = list(request.user.study_groups.all())
        my_sessions = list(
            request.user.hosted_study_sessions.filter(starts_at__gte=now)
        )
    else:
        member_group_ids = set()
        rsvped_session_ids = set()
        my_upcoming_sessions = []
        my_partner_listings = []
        received_invitations = []
        sent_invitations = []
        my_groups = []
        my_sessions = []

    pending_invite_count = sum(
        1
        for inv in received_invitations
        if inv.status == StudyInvitation.Status.PENDING
    )
    schedule_badge_count = len(my_upcoming_sessions) + pending_invite_count

    active_tab = request.GET.get("tab", "").strip()
    if active_tab not in VALID_LIST_TABS:
        active_tab = "sessions" if session_type else "groups"
    if active_tab == "schedule" and not request.user.is_authenticated:
        active_tab = "groups"

    return render(
        request,
        "studygroups/group_list.html",
        {
            "groups": groups,
            "sessions": sessions,
            "partner_listings": partner_listings,
            "query": q,
            "course_filter": course,
            "session_type": session_type,
            "silent_only": silent_only,
            "session_types": StudySession.SessionType.choices,
            "member_group_ids": member_group_ids,
            "rsvped_session_ids": rsvped_session_ids,
            "my_upcoming_sessions": my_upcoming_sessions,
            "my_partner_listings": my_partner_listings,
            "received_invitations": received_invitations,
            "sent_invitations": sent_invitations,
            "pending_invite_count": pending_invite_count,
            "schedule_badge_count": schedule_badge_count,
            "my_groups": my_groups,
            "my_sessions": my_sessions,
            "active_tab": active_tab,
            "open_modal": open_modal,
            "group_form": group_form or StudyGroupForm(),
            "session_form": session_form or StudySessionForm(),
            "partner_form": partner_form or StudyPartnerListingForm(),
        },
    )


def group_list(request):
    """Browse and search course-specific study groups, sessions, and peers."""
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
    return _render_group_list(request, group_form=form, open_modal="create-group")


def _can_manage_group(user, group):
    return user.is_authenticated and (
        user.is_staff or group.creator_id == user.id
    )


def _render_group_detail(
    request, group, session_form=None, edit_form=None, open_modal=""
):
    members = [
        {
            "user": u,
            "label": display_name(u),
            "verified": is_verified_user(u),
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
    active_tab = request.GET.get("tab", "sessions").strip()
    if active_tab not in VALID_DETAIL_TABS:
        active_tab = "sessions"

    return render(
        request,
        "studygroups/group_detail.html",
        {
            "group": group,
            "members": members,
            "is_member": group.is_member(request.user),
            "can_manage_group": _can_manage_group(request.user, group),
            "group_sessions": group_sessions,
            "rsvped_session_ids": rsvped_session_ids,
            "active_tab": active_tab,
            "open_modal": open_modal,
            "session_form": session_form or StudySessionForm(group=group),
            "edit_form": edit_form or StudyGroupForm(instance=group),
        },
    )


def group_detail(request, pk):
    group = get_object_or_404(
        StudyGroup.objects.select_related("creator", "conversation").prefetch_related(
            "members__profile"
        ),
        pk=pk,
    )
    return _render_group_detail(request, group)


@login_required
@require_POST
def group_edit(request, pk):
    group = get_object_or_404(StudyGroup, pk=pk)
    if not _can_manage_group(request.user, group):
        return HttpResponseForbidden(
            "Only the group creator or staff can edit this group."
        )
    form = StudyGroupForm(request.POST, instance=group)
    if form.is_valid():
        form.save()
        messages.success(request, f"Updated study group {group.name}.")
        return redirect("study_group_detail", pk=group.pk)
    return _render_group_detail(
        request, group, edit_form=form, open_modal="edit-group"
    )


@login_required
@require_POST
def group_delete(request, pk):
    group = get_object_or_404(StudyGroup, pk=pk)
    if not _can_manage_group(request.user, group):
        return HttpResponseForbidden(
            "Only the group creator or staff can delete this group."
        )
    group_name = group.name
    group.delete()
    messages.success(request, f"Deleted study group {group_name}.")
    return redirect("study_group_list")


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
        invited = 0
        if form.cleaned_data.get("invite_peers"):
            invited = _invite_matching_peers(request, session)
        if invited:
            messages.success(
                request,
                f"Posted study session {session.title} and invited {invited} classmate(s).",
            )
        else:
            messages.success(request, f"Posted study session {session.title}.")
        return redirect("study_group_list")
    return _render_group_list(request, session_form=form, open_modal="post-session")


@login_required
@require_POST
def group_session_create(request, pk):
    group = get_object_or_404(
        StudyGroup.objects.select_related("creator", "conversation").prefetch_related(
            "members__profile"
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
        invited = 0
        if form.cleaned_data.get("invite_peers"):
            invited = _invite_matching_peers(request, session)
        if invited:
            messages.success(
                request,
                f"Posted group session {session.title} and invited {invited} classmate(s).",
            )
        else:
            messages.success(request, f"Posted group session {session.title}.")
        return redirect("study_group_detail", pk=group.pk)
    return _render_group_detail(
        request, group, session_form=form, open_modal="group-session"
    )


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


@login_required
@require_POST
def partner_listing_save(request):
    form = StudyPartnerListingForm(request.POST)
    if form.is_valid():
        listing, _ = StudyPartnerListing.objects.update_or_create(
            user=request.user,
            course_code=form.cleaned_data["course_code"],
            defaults={
                "course_name": form.cleaned_data["course_name"],
                "focus": form.cleaned_data["focus"],
                "is_active": True,
            },
        )
        messages.success(
            request,
            f"Listed yourself as looking for a {listing.course_code} study partner.",
        )
        return redirect("study_group_list")
    return _render_group_list(request, partner_form=form, open_modal="add-partner")


@login_required
@require_POST
def partner_listing_remove(request, pk):
    listing = get_object_or_404(StudyPartnerListing, pk=pk)
    if listing.user_id != request.user.pk:
        return render(request, "spaces/forbidden.html", status=403)
    code = listing.course_code
    listing.delete()
    messages.success(request, f"Removed {code} partner listing.")
    return redirect("study_group_list")


@login_required
@require_POST
def invitation_send(request):
    raw_recipient = request.POST.get("recipient_id", "").strip()
    try:
        recipient_pk = int(raw_recipient)
    except ValueError:
        return HttpResponseBadRequest("Choose a valid classmate to invite.")
    recipient = User.objects.filter(pk=recipient_pk).first()
    if recipient is None or recipient.pk == request.user.pk:
        return HttpResponseBadRequest("Choose a valid classmate to invite.")

    course_code = normalize_course_code(request.POST.get("course_code", ""))
    if not course_code:
        return HttpResponseBadRequest("Course code is required.")

    group_id = request.POST.get("group_id", "").strip()
    session_id = request.POST.get("session_id", "").strip()
    group = get_object_or_404(StudyGroup, pk=group_id) if group_id else None
    session = get_object_or_404(StudySession, pk=session_id) if session_id else None

    send_study_invitation(
        sender=request.user,
        recipient=recipient,
        course_code=course_code,
        group=group,
        session=session,
        message=request.POST.get("message", ""),
    )
    messages.success(request, f"Sent study invitation to {display_name(recipient)}.")
    return redirect("study_group_list")


@login_required
@require_POST
def invitation_respond(request, pk):
    invitation = get_object_or_404(StudyInvitation, pk=pk)
    if invitation.recipient_id != request.user.pk:
        return render(request, "spaces/forbidden.html", status=403)

    action = request.POST.get("action", "")
    if action == "accept":
        invitation.status = StudyInvitation.Status.ACCEPTED
        invitation.save(update_fields=["status"])
        if invitation.group is not None:
            invitation.group.ensure_conversation()
            invitation.group.add_member(request.user)
        if invitation.session is not None:
            invitation.session.attendees.add(request.user)
        messages.success(request, "Invitation accepted.")
    elif action == "decline":
        invitation.status = StudyInvitation.Status.DECLINED
        invitation.save(update_fields=["status"])
        messages.success(request, "Invitation declined.")
    else:
        return HttpResponseBadRequest("Unknown invitation action.")

    return redirect("study_group_list")
