from django import forms

from src.queries.exercises import exercise_name_exists

MOVEMENT_CATEGORIES = [
    ("PUSH", "Push"),
    ("PULL", "Pull"),
    ("SQUAT", "Squat"),
    ("HINGE", "Hinge"),
    ("CORE", "Core"),
    ("CARDIO", "Cardio"),
]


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