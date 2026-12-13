from django import forms
from django.contrib.auth.password_validation import validate_password

from src.queries.accounts import email_exists, username_exists


class CreateAccountForm(forms.Form):
    username = forms.CharField(max_length=50)
    first_name = forms.CharField(max_length=50)
    middle_name = forms.CharField(max_length=50, required=False)
    last_name = forms.CharField(max_length=50)
    email = forms.EmailField(max_length=100)
    password = forms.CharField(
        widget=forms.PasswordInput,
        validators=[validate_password],
    )
    password_confirm = forms.CharField(widget=forms.PasswordInput)

    def clean_username(self):
        username = self.cleaned_data["username"].strip()
        if username_exists(username):
            raise forms.ValidationError("That username is already taken.")
        return username

    def clean_email(self):
        email = self.cleaned_data["email"].strip()
        if email_exists(email):
            raise forms.ValidationError("An account with this email already exists.")
        return email

    def clean(self):
        cleaned_data = super().clean()
        if cleaned_data and cleaned_data.get("password") != cleaned_data.get("password_confirm"):
            self.add_error("password_confirm", "Passwords do not match.")
        return cleaned_data


class CreateAdminForm(CreateAccountForm):
    role = forms.CharField(max_length=50)
    permission_level = forms.IntegerField(min_value=1, max_value=4)


class LoginForm(forms.Form):
    username = forms.CharField(max_length=50)
    password = forms.CharField(widget=forms.PasswordInput)