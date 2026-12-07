
# Source / AI Citation
# Description: Messaging inbox, direct/broadcast thread views, member @username labels, and duplicate open spam report prevention
# AI Use: Updated with Google Antigravity (Gemini) on 2026-12-07.
#   Prompt: "Block duplicate pending spam reports on the same public conversation and display usernames alongside full names."

from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.http import HttpResponseBadRequest
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from spaces.models import display_name

from .forms import (
    AddMemberForm,
    BroadcastConversationForm,
    DirectMessageForm,
    StartConversationForm,
)
from .models import Conversation, ConversationReport, DirectMessage, format_user_label

User = get_user_model()


def _render_inbox(request, start_form=None, broadcast_form=None):
    conversations = list(
        request.user.conversations.filter(is_broadcast=False)
        .prefetch_related("members")
        .all()
    )
    for conv in conversations:
        conv.display_label = conv.label_for(request.user)

    broadcasts = list(Conversation.objects.filter(is_broadcast=True))

    return render(
        request,
        "messaging/inbox.html",
        {
            "conversations": conversations,
            "broadcasts": broadcasts,
            "start_form": start_form or StartConversationForm(),
            "broadcast_form": broadcast_form or BroadcastConversationForm(),
        },
    )


@login_required
def inbox(request):
    return _render_inbox(request)


@login_required
@require_POST
def conversation_start(request):
    form = StartConversationForm(request.POST)

    if form.is_valid():
        recipient = form.cleaned_data["recipient"]
        title = form.cleaned_data["title"].strip()

        conversation = Conversation.objects.create(title=title)
        conversation.members.add(request.user, recipient)

        DirectMessage.objects.create(
            conversation=conversation,
            sender=request.user,
            body=form.cleaned_data["body"],
        )

        return redirect("conversation_detail", pk=conversation.pk)

    return _render_inbox(request, start_form=form)


@login_required
@require_POST
def broadcast_start(request):
    form = BroadcastConversationForm(request.POST)

    if form.is_valid():
        conversation = Conversation.objects.create(
            title=form.cleaned_data["title"],
            is_broadcast=True,
        )

        conversation.members.add(request.user)

        DirectMessage.objects.create(
            conversation=conversation,
            sender=request.user,
            body=form.cleaned_data["body"],
        )

        return redirect("conversation_detail", pk=conversation.pk)

    return _render_inbox(request, broadcast_form=form)


def _render_conversation(
    request, conversation, message_form=None, member_form=None
):
    members = [
        {
            "user": u,
            "label": format_user_label(u),
            "is_admin": u.is_staff or u.is_superuser,
        }
        for u in conversation.members.all()
    ]

    return render(
        request,
        "messaging/conversation_detail.html",
        {
            "conversation": conversation,
            "display_label": conversation.label_for(request.user),
            "members": members,
            "chat_messages": conversation.messages.select_related("sender").all(),
            "message_form": message_form or DirectMessageForm(),
            "member_form": member_form or AddMemberForm(),
        },
    )


@login_required
def conversation_detail(request, pk):
    conversation = get_object_or_404(
        Conversation.objects.prefetch_related("members"),
        pk=pk,
    )

    if not conversation.is_member(request.user):
        return render(request, "spaces/forbidden.html", status=403)

    return _render_conversation(request, conversation)


@login_required
@require_POST
def conversation_send(request, pk):
    conversation = get_object_or_404(
        Conversation.objects.prefetch_related("members"),
        pk=pk,
    )

    if not conversation.is_member(request.user):
        return render(request, "spaces/forbidden.html", status=403)

    form = DirectMessageForm(request.POST)

    if form.is_valid():
        DirectMessage.objects.create(
            conversation=conversation,
            sender=request.user,
            body=form.cleaned_data["body"],
        )

        Conversation.objects.filter(pk=conversation.pk).update(
            updated_at=timezone.now()
        )

        return redirect("conversation_detail", pk=conversation.pk)

    return _render_conversation(
        request,
        conversation,
        message_form=form,
    )


@login_required
@require_POST
def conversation_add_member(request, pk):
    conversation = get_object_or_404(
        Conversation.objects.prefetch_related("members"),
        pk=pk,
    )

    if not conversation.is_member(request.user):
        return render(request, "spaces/forbidden.html", status=403)

    form = AddMemberForm(request.POST)

    if form.is_valid():
        new_member = form.cleaned_data["member"]

        conversation.members.add(new_member)

        messages.success(
            request,
            f"Added {display_name(new_member)} to the conversation.",
        )

        return redirect("conversation_detail", pk=conversation.pk)

    return _render_conversation(
        request,
        conversation,
        member_form=form,
    )


@login_required
@require_POST
def conversation_report(request, pk):
    """Allow signed-in users to report inappropriate public conversations."""

    conversation = get_object_or_404(
        Conversation,
        pk=pk,
        is_broadcast=True,
    )

    reason = request.POST.get("reason", "").strip()

    if not reason or len(reason) > 2000:
        return HttpResponseBadRequest(
            "Provide a reason between 1 and 2000 characters."
        )

    if ConversationReport.objects.filter(
        conversation=conversation,
        status=ConversationReport.Status.OPEN,
    ).exists():
        messages.warning(
            request,
            "This conversation has already been reported and is pending administrator review.",
        )
        return redirect("conversation_detail", pk=conversation.pk)

    ConversationReport.objects.create(
        conversation=conversation,
        reporter=request.user,
        reason=reason,
    )

    messages.success(
        request,
        "Your report has been submitted for administrator review.",
    )

    return redirect("conversation_detail", pk=conversation.pk)
