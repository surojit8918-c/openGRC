from django import forms
from django.contrib.auth import authenticate


class EmailLoginForm(forms.Form):

    email = forms.EmailField(
        label="Email Address",
        widget=forms.EmailInput(attrs={
            "placeholder": "Enter your email",
            "autofocus": True
        })
    )

    password = forms.CharField(
        label="Password",
        widget=forms.PasswordInput(attrs={
            "placeholder": "Enter your password"
        })
    )

    def __init__(self, request=None, *args, **kwargs):
        self.request = request
        self.user = None
        super().__init__(*args, **kwargs)

    def clean(self):
        cleaned_data = super().clean()

        email = cleaned_data.get("email")
        password = cleaned_data.get("password")

        if email and password:
            self.user = authenticate(
                self.request,
                email=email.lower(),
                password=password
            )

            if self.user is None:
                raise forms.ValidationError(
                    "Invalid email or password."
                )

        return cleaned_data

    def get_user(self):
        return self.user