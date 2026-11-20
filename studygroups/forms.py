from django import forms

from .models import StudyGroup, normalize_course_code


class StudyGroupForm(forms.ModelForm):
    class Meta:
        model = StudyGroup
        fields = ["name", "course_code", "course_name", "description"]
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
