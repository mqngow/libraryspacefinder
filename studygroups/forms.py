# Source / AI Citation
# Description: Study group/session forms with case-insensitive duplicate group validation and Silent Working option
# AI Use: Updated with Google Antigravity (Gemini) on 2026-12-07.
#   Prompt: "Prevent creating duplicate study groups with the same course code and name, and add a Silent Working checkbox."

from django import forms

from spaces.models import Space

from .models import (
    StudyGroup,
    StudyPartnerListing,
    StudySession,
    normalize_course_code,
)

DATETIME_FORMATS = ["%Y-%m-%dT%H:%M", "%Y-%m-%d %H:%M", "%Y-%m-%d %H:%M:%S"]


class StudyGroupForm(forms.ModelForm):
    class Meta:
        model = StudyGroup
        fields = [
            "name",
            "course_code",
            "course_name",
            "description",
            "is_silent_working",
        ]
        widgets = {
            "name": forms.TextInput(
                attrs={"class": "input", "placeholder": "e.g. CS 3240 Exam Prep"}
            ),
            "course_code": forms.TextInput(
                attrs={"class": "input", "placeholder": "e.g. CS 3240"}
            ),
            "course_name": forms.TextInput(
                attrs={"class": "input", "placeholder": "e.g. Software Engineering"}
            ),
            "description": forms.Textarea(
                attrs={
                    "class": "input",
                    "rows": 3,
                    "placeholder": "What are you studying or working on?",
                }
            ),
        }

    def clean_name(self):
        name = self.cleaned_data["name"].strip()
        if not name:
            raise forms.ValidationError("Enter a group name.")
        return name

    def clean_course_code(self):
        code = normalize_course_code(self.cleaned_data["course_code"])
        if not code:
            raise forms.ValidationError("Enter a course code (e.g. CS 3240).")
        return code

    def clean_course_name(self):
        return self.cleaned_data["course_name"].strip()

    def clean_description(self):
        return self.cleaned_data["description"].strip()

    def clean(self):
        cleaned = super().clean()
        name = cleaned.get("name")
        course_code = cleaned.get("course_code")
        if name and course_code:
            existing = StudyGroup.objects.filter(
                course_code__iexact=course_code,
                name__iexact=name,
            )
            if self.instance.pk:
                existing = existing.exclude(pk=self.instance.pk)
            if existing.exists():
                self.add_error(
                    "name",
                    "A study group with this course code and name already exists.",
                )
        return cleaned


class StudySessionForm(forms.ModelForm):
    starts_at = forms.DateTimeField(
        label="Starts at",
        input_formats=DATETIME_FORMATS,
        widget=forms.DateTimeInput(
            attrs={"class": "input", "type": "datetime-local"},
            format="%Y-%m-%dT%H:%M",
        ),
    )
    ends_at = forms.DateTimeField(
        label="Ends at (optional)",
        required=False,
        input_formats=DATETIME_FORMATS,
        widget=forms.DateTimeInput(
            attrs={"class": "input", "type": "datetime-local"},
            format="%Y-%m-%dT%H:%M",
        ),
    )
    invite_peers = forms.BooleanField(
        required=False,
        initial=True,
        label="Send in-app invitations to classmates looking for study partners in this course",
    )

    class Meta:
        model = StudySession
        fields = [
            "title",
            "course_code",
            "course_name",
            "session_type",
            "starts_at",
            "ends_at",
            "space",
            "location_note",
            "description",
        ]
        widgets = {
            "title": forms.TextInput(
                attrs={"class": "input", "placeholder": "e.g. Midterm Review Session"}
            ),
            "course_code": forms.TextInput(
                attrs={"class": "input", "placeholder": "e.g. CS 3240"}
            ),
            "course_name": forms.TextInput(
                attrs={"class": "input", "placeholder": "e.g. Software Engineering"}
            ),
            "session_type": forms.Select(attrs={"class": "input"}),
            "space": forms.Select(attrs={"class": "input"}),
            "location_note": forms.TextInput(
                attrs={"class": "input", "placeholder": "e.g. Shannon 3rd floor tables"}
            ),
            "description": forms.Textarea(
                attrs={
                    "class": "input",
                    "rows": 3,
                    "placeholder": "Topics to cover, materials to bring, or goals",
                }
            ),
        }

    def __init__(self, *args, group=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.group = group
        self.fields["space"].queryset = Space.objects.select_related("library").filter(
            is_closed=False
        )
        self.fields["space"].empty_label = "No specific room / TBD"
        self.fields["space"].required = False
        if group is not None:
            self.fields["course_code"].required = False
            self.fields["course_code"].initial = group.course_code
            self.fields["course_name"].initial = group.course_name

    def clean_title(self):
        title = self.cleaned_data["title"].strip()
        if not title:
            raise forms.ValidationError("Enter a session title.")
        return title

    def clean_course_code(self):
        code = normalize_course_code(self.cleaned_data["course_code"])
        if not code and self.group is not None:
            code = self.group.course_code
        if not code:
            raise forms.ValidationError("Enter a course code (e.g. CS 3240).")
        return code

    def clean_course_name(self):
        name = self.cleaned_data["course_name"].strip()
        if not name and self.group is not None:
            return self.group.course_name
        return name

    def clean_location_note(self):
        return self.cleaned_data["location_note"].strip()

    def clean_description(self):
        return self.cleaned_data["description"].strip()

    def clean(self):
        cleaned = super().clean()
        starts_at = cleaned.get("starts_at")
        ends_at = cleaned.get("ends_at")
        if starts_at and ends_at and ends_at <= starts_at:
            self.add_error("ends_at", "End time must be after start time.")
        return cleaned


class StudyPartnerListingForm(forms.ModelForm):
    class Meta:
        model = StudyPartnerListing
        fields = ["course_code", "course_name", "focus"]
        widgets = {
            "course_code": forms.TextInput(
                attrs={"class": "input", "placeholder": "e.g. ECON 2010"}
            ),
            "course_name": forms.TextInput(
                attrs={"class": "input", "placeholder": "e.g. Microeconomics"}
            ),
            "focus": forms.TextInput(
                attrs={
                    "class": "input",
                    "placeholder": "e.g. Problem sets and midterm prep",
                }
            ),
        }

    def clean_course_code(self):
        code = normalize_course_code(self.cleaned_data["course_code"])
        if not code:
            raise forms.ValidationError("Enter a course code (e.g. ECON 2010).")
        return code

    def clean_course_name(self):
        return self.cleaned_data["course_name"].strip()

    def clean_focus(self):
        return self.cleaned_data["focus"].strip()
