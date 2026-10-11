from django import forms

from .models import Space


class SpaceForm(forms.ModelForm):
    class Meta:
        model = Space
        fields = ["library", "name", "space_type", "floor", "capacity", "description"]
        widgets = {
            "library": forms.Select(attrs={"class": "input"}),
            "name": forms.TextInput(attrs={"class": "input"}),
            "space_type": forms.Select(attrs={"class": "input"}),
            "floor": forms.TextInput(attrs={"class": "input"}),
            "capacity": forms.NumberInput(attrs={"class": "input", "min": 1}),
            "description": forms.Textarea(attrs={"class": "input", "rows": 4}),
        }
