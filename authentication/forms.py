from django import forms
from django.contrib.auth.password_validation import validate_password

from src.queries import get_exercise_query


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

    def clean(self):
        cleaned_data = super().clean()
        if cleaned_data and cleaned_data.get("password") != cleaned_data.get("password_confirm"):
            self.add_error("password_confirm", "Passwords do not match.")
        return cleaned_data

class CreateAdminForm(CreateAccountForm):
    role = forms.CharField(max_length = 50)
    permission_level = forms.IntegerField(min_value=1, max_value=4)

class CreateMemberForm(forms.Form):
    date_of_birth = forms.DateField(
        widget=forms.DateInput(attrs={"type": "date"})
    )
    sex = forms.ChoiceField(choices=[("M", "Male"), ("F", "Female"), ("O", "Other")])
    height = forms.IntegerField(min_value=1)
    training_experience_level = forms.TypedChoiceField(
        choices=[
            (1, "Beginner"),
            (2, "Novice"),
            (3, "Intermediate"),
            (4, "Advanced"),
        ],
        coerce=int,
    )

    preferred_units = forms.ChoiceField(choices=[
        ("lbs", "Pounds (lbs)"),
        ("kg", "Kilograms (kg)"),
    ])

class LoginForm(forms.Form):
    username = forms.CharField(max_length=50)
    password = forms.CharField(widget=forms.PasswordInput)

class PRForm(forms.Form):
    pr_type = forms.ChoiceField(choices=[
        ("WEIGHT_PR", "Weight"),
        ("TIME_PR", "Time"),
    ])

    exercise_id = forms.ChoiceField(
        label="Exercise",
        choices=[],
        widget=forms.Select(attrs={"id": "exercise-select"}),
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["exercise_id"].choices = get_exercise_query()

