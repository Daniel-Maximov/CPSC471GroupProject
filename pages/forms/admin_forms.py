from django import forms

from .account_forms import CreateAccountForm


class CreateAdminForm(CreateAccountForm):
    role = forms.CharField(max_length=50)
    permission_level = forms.IntegerField(min_value=1, max_value=4)