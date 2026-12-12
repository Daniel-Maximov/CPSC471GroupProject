from decimal import Decimal, ROUND_HALF_UP

from django import forms
from django.contrib.auth.password_validation import validate_password
from src.queries.exercises import get_exercise_choices, exercise_name_exists
from src.queries.accounts import email_exists, username_exists
from django.utils import timezone

MOVEMENT_CATEGORIES = [
    ("PUSH", "Push"),
    ("PULL", "Pull"),
    ("SQUAT", "Squat"),
    ("HINGE", "Hinge"),
    ("CORE", "Core"),
    ("CARDIO", "Cardio"),
]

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
    role = forms.CharField(max_length = 50)
    permission_level = forms.IntegerField(min_value=1, max_value=4)

class CreateMemberForm(forms.Form):
    date_of_birth = forms.DateField(
        widget=forms.DateInput(attrs={"type": "date"})
    )
    sex = forms.ChoiceField(choices=[("M", "Male"), ("F", "Female"), ("O", "Other")])
    height = forms.DecimalField(min_value=1, max_digits=5, decimal_places=1)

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

    def clean_date_of_birth(self):
        dob = self.cleaned_data["date_of_birth"]
        today = timezone.localdate()
        if dob > today:
            raise forms.ValidationError("Date of birth can't be in the future.")
        age = today.year - dob.year - ((today.month, today.day) < (dob.month, dob.day))
        if age < 13:
            raise forms.ValidationError("You must be at least 13 years old to sign up.")
        if age > 120:
            raise forms.ValidationError("Please enter a valid date of birth.")
        return dob

    def clean(self):
        cleaned = super().clean()
        height, units = cleaned.get("height"), cleaned.get("preferred_units")
        if height is None or units is None:
            return cleaned                      # field errors are already shown

        # Imperial members enter inches; the database always stores whole centimetres
        cm = height * Decimal("2.54") if units == "lbs" else height
        cm = int(cm.quantize(Decimal("1"), rounding=ROUND_HALF_UP))

        if not 50 <= cm <= 272:
            unit_hint = "20 and 107 inches" if units == "lbs" else "50 and 272 cm"
            self.add_error("height", f"Height must be between {unit_hint}.")
        else:
            cleaned["height"] = cm
        return cleaned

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
        self.fields["exercise_id"].choices = get_exercise_choices()

class CreateExerciseForm(forms.Form):
    name = forms.CharField(max_length=100)
    is_bodyweight = forms.TypedChoiceField(
        choices=[("false", "Loaded"), ("true", "Unloaded")],
        coerce=lambda v: v == "true",
        initial="false",
    )
    movement_category = forms.ChoiceField(choices=MOVEMENT_CATEGORIES)
    description = forms.CharField(max_length=255, required=False)

    def clean_name(self):
        name = self.cleaned_data["name"].strip()
        if not name:
            raise forms.ValidationError("Name cannot be blank.")
        if exercise_name_exists(name):
            raise forms.ValidationError("An exercise with this name already exists.")
        return name

class EditExerciseForm(forms.Form):
    name = forms.CharField(max_length=100)
    is_bodyweight = forms.TypedChoiceField(
        choices=[("false", "Loaded"), ("true", "Unloaded")],
        coerce=lambda v: v == "true",
    )
    movement_category = forms.ChoiceField(choices=MOVEMENT_CATEGORIES)
    description = forms.CharField(max_length=255, required=False)
    is_active = forms.BooleanField(required=False)

    def __init__(self, *args, exercise_id=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.exercise_id = exercise_id

    def clean_name(self):
        name = self.cleaned_data["name"].strip()
        if not name:
            raise forms.ValidationError("Name cannot be blank.")
        if exercise_name_exists(name, exclude_id=self.exercise_id):
            raise forms.ValidationError("An exercise with this name already exists.")
        return name
