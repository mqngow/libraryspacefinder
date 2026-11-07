from django import forms
from django.contrib.auth import get_user_model
from django.db.models import Q

from spaces.forms import _clean_message

User = get_user_model()


def _find_user(identifier):
    identifier = identifier.strip()
    if not identifier:
        raise forms.ValidationError("Enter a username or email.")
    user = User.objects.filter(
        Q(username__iexact=identifier) | Q(email__iexact=identifier)
    ).first()
    if not user:
        raise forms.ValidationError("No user found with that username or email.")
    return user


class StartConversationForm(forms.Form):
    recipient = forms.CharField(
        label="To (username or email)",
        max_length=254,
        widget=forms.TextInput(
            attrs={"class": "input", "placeholder": "Username or email"}
        ),
    )
    title = forms.CharField(
        label="Subject / Study Group Name (optional)",
        max_length=200,
        required=False,
        widget=forms.TextInput(
            attrs={"class": "input", "placeholder": "e.g. CS 3240 Study Session"}
        ),
    )
    body = forms.CharField(
        label="Message",
        strip=False,
        widget=forms.Textarea(
            attrs={"class": "input", "rows": 3, "placeholder": "Write a message..."}
        ),
    )

    def clean_recipient(self):
        return _find_user(self.cleaned_data["recipient"])

    def clean_body(self):
        return _clean_message(self.cleaned_data["body"])


class DirectMessageForm(forms.Form):
    body = forms.CharField(
        label="Message",
        strip=False,
        widget=forms.Textarea(
            attrs={"class": "input", "rows": 3, "placeholder": "Write a message..."}
        ),
    )

    def clean_body(self):
        return _clean_message(self.cleaned_data["body"])


class AddMemberForm(forms.Form):
    member = forms.CharField(
        label="Add member (username or email)",
        max_length=254,
        widget=forms.TextInput(
            attrs={"class": "input", "placeholder": "Username or email"}
        ),
    )

    def clean_member(self):
        return _find_user(self.cleaned_data["member"])


class BroadcastConversationForm(forms.Form):
    title = forms.CharField(
        label="Topic / Group Title",
        max_length=200,
        widget=forms.TextInput(
            attrs={
                "class": "input",
                "placeholder": "e.g. Midterm Study Group or General Announcement",
            }
        ),
    )
    body = forms.CharField(
        label="Message",
        strip=False,
        widget=forms.Textarea(
            attrs={"class": "input", "rows": 3, "placeholder": "Write a message to all users..."}
        ),
    )

    def clean_title(self):
        title = self.cleaned_data["title"].strip()
        if not title:
            raise forms.ValidationError("Enter a topic title.")
        return title

    def clean_body(self):
        return _clean_message(self.cleaned_data["body"])
