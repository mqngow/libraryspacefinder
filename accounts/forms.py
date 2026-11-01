from django import forms

from .models import Profile

PICTURE_MAX_BYTES = 5 * 1024 * 1024


class ProfilePictureForm(forms.ModelForm):
    class Meta:
        model = Profile
        fields = ["picture"]
        labels = {"picture": "Profile picture"}
        widgets = {
            "picture": forms.FileInput(attrs={"accept": "image/*"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["picture"].required = True

    def clean_picture(self):
        picture = self.cleaned_data.get("picture")
        if picture and picture.size > PICTURE_MAX_BYTES:
            raise forms.ValidationError("Keep the picture under 5 MB.")
        return picture
