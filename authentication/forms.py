from django import forms
from django.contrib.auth.password_validation import validate_password
from src.queries.exercises import get_exercise_choices, exercise_name_exists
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

    def clean_date_of_birth(self):
        dob = self.cleaned_data["date_of_birth"]
        if dob > timezone.localdate():
            raise forms.ValidationError("Date of birth can't be in the future.")
        return dob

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
