from django import forms

from .models import ConditionReply, ConditionReport, Space

MESSAGE_MAX_LENGTH = 2000
IMAGE_MAX_BYTES = 5 * 1024 * 1024


class SpaceForm(forms.ModelForm):
    class Meta:
        model = Space
        fields = [
            "library",
            "name",
            "space_type",
            "floor",
            "capacity",
            "description",
            "is_closed",
            "closure_reason",
            *Space.AMENITY_FIELDS,
        ]
        widgets = {
            "library": forms.Select(attrs={"class": "input"}),
            "name": forms.TextInput(attrs={"class": "input"}),
            "space_type": forms.Select(attrs={"class": "input"}),
            "floor": forms.TextInput(attrs={"class": "input"}),
            "capacity": forms.NumberInput(attrs={"class": "input", "min": 1}),
            "description": forms.Textarea(attrs={"class": "input", "rows": 4}),
            "closure_reason": forms.Select(attrs={"class": "input"}),
        }

    def clean(self):
        cleaned_data = super().clean()
        if not cleaned_data.get("is_closed"):
            cleaned_data["closure_reason"] = ""
        elif not cleaned_data.get("closure_reason"):
            self.add_error("closure_reason", "Choose a reason for the closure.")
        return cleaned_data


def _clean_message(body):
    body = body.strip()
    if not body:
        raise forms.ValidationError("Write a message.")
    if len(body) > MESSAGE_MAX_LENGTH:
        raise forms.ValidationError("Keep the message under 2,000 characters.")
    return body


class ConditionReportForm(forms.ModelForm):
    class Meta:
        model = ConditionReport
        fields = ["category", "body", "image"]
        labels = {"body": "Message", "image": "Photo (optional)"}
        widgets = {
            "category": forms.Select(attrs={"class": "input"}),
            "body": forms.Textarea(
                attrs={
                    "class": "input",
                    "rows": 4,
                    "maxlength": MESSAGE_MAX_LENGTH,
                    "placeholder": "What is wrong with this space?",
                }
            ),
            "image": forms.ClearableFileInput(
                attrs={"class": "input", "accept": "image/*"}
            ),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["category"].choices = [("", "Choose a condition")] + list(
            ConditionReport.Category.choices
        )
        # Keep whitespace so clean_body can reject a blank message itself.
        self.fields["body"].strip = False

    def clean_body(self):
        return _clean_message(self.cleaned_data["body"])

    def clean_image(self):
        image = self.cleaned_data.get("image")
        if image and image.size > IMAGE_MAX_BYTES:
            raise forms.ValidationError("Keep the photo under 5 MB.")
        return image


class ConditionReplyForm(forms.ModelForm):
    class Meta:
        model = ConditionReply
        fields = ["body"]
        labels = {"body": "Reply"}
        widgets = {
            "body": forms.Textarea(
                attrs={
                    "class": "input",
                    "rows": 3,
                    "maxlength": MESSAGE_MAX_LENGTH,
                    "placeholder": "Reply to this report",
                }
            ),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["body"].strip = False

    def clean_body(self):
        return _clean_message(self.cleaned_data["body"])
