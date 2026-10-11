from django import forms

from .models import Space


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
