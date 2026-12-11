from django import forms
from django.utils import timezone

from pages.constraint_queries import get_body_regions
from src.queries import get_exercise_query

SEVERITY_CHOICES = [
    (1, "1 – Mild"),
    (2, "2"),
    (3, "3 – Moderate"),
    (4, "4"),
    (5, "5 – Severe"),
]

PSYCHOLOGICAL_TYPE_CHOICES = [
    ("INTRAPERSONAL", "Intrapersonal: directed at myself (e.g. low motivation, performance anxiety)"),
    ("INTERPERSONAL", "Interpersonal: around other people (e.g. crowded gyms, feeling watched)"),
]

RESTRICTION_CHOICES = [
    ("", "No effect"),
    ("MODIFIED", "Modify"),
    ("EXCLUDED", "Avoid"),
]

RESTRICTION_PREFIX = "restrict_"


class HealthConstraintForm(forms.Form):
    onset_date = forms.DateField(widget=forms.DateInput(attrs={"type": "date"}))
    expected_resolution_date = forms.DateField(
        required=False,
        widget=forms.DateInput(attrs={"type": "date"}),
    )
    severity_level = forms.TypedChoiceField(choices=SEVERITY_CHOICES, coerce=int, initial=3)
    notes = forms.CharField(
        max_length=500,
        required=False,
        widget=forms.Textarea(attrs={"rows": 3, "maxlength": 500}),
    )

    # Structural (physical) part
    is_structural = forms.BooleanField(required=False, label="Physical limitation")
    region_id = forms.TypedChoiceField(
        required=False,
        coerce=int,
        empty_value=None,
        label="Body region",
        choices=[],
    )
    movement_limitation = forms.CharField(
        max_length=255,
        required=False,
        label="What movement is limited?",
        widget=forms.TextInput(attrs={"placeholder": "e.g. can't bend past 90°, no impact"}),
    )

    # Psychological part
    is_psychological = forms.BooleanField(required=False, label="Psychological constraint")
    psychological_types = forms.MultipleChoiceField(
        required=False,
        choices=PSYCHOLOGICAL_TYPE_CHOICES,
        widget=forms.CheckboxSelectMultiple,
        label="Type",
    )
    psychological_description = forms.CharField(
        max_length=500,
        required=False,
        label="Describe it",
        widget=forms.Textarea(attrs={"rows": 3, "maxlength": 500}),
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["region_id"].choices = [("", "Choose a body region")] + list(get_body_regions())

        # One dropdown per exercise: no effect / modify / avoid  → RESTRICTS rows
        self._exercises = list(get_exercise_query())
        for exercise_id, _name in self._exercises:
            self.fields[f"{RESTRICTION_PREFIX}{exercise_id}"] = forms.ChoiceField(
                choices=RESTRICTION_CHOICES,
                required=False,
            )

    def restriction_rows(self):
        """[(exercise name, bound field), ...] for the template's exercise table."""
        return [(name, self[f"{RESTRICTION_PREFIX}{exercise_id}"]) for exercise_id, name in self._exercises]

    def clean(self):
        cleaned = super().clean()
        is_structural = cleaned.get("is_structural")
        is_psychological = cleaned.get("is_psychological")

        # Assumption 19: every constraint is physical, psychological, or both.
        if not is_structural and not is_psychological:
            raise forms.ValidationError("Choose at least one kind: physical, psychological, or both.")

        if is_structural and not cleaned.get("region_id"):
            self.add_error("region_id", "Choose the body region this affects.")
        if is_psychological and not cleaned.get("psychological_types"):
            self.add_error("psychological_types", "Choose intrapersonal, interpersonal, or both.")

        # Ignore the fields of a kind that wasn't ticked.
        if not is_structural:
            cleaned["region_id"] = None
            cleaned["movement_limitation"] = ""
        if not is_psychological:
            cleaned["psychological_types"] = []
            cleaned["psychological_description"] = ""

        onset = cleaned.get("onset_date")
        expected = cleaned.get("expected_resolution_date")
        if onset and onset > timezone.localdate():
            self.add_error("onset_date", "The start date can't be in the future.")
        if onset and expected and expected < onset:
            self.add_error("expected_resolution_date", "Expected resolution can't be before the start date.")

        cleaned["restrictions"] = [
            (exercise_id, cleaned[f"{RESTRICTION_PREFIX}{exercise_id}"])
            for exercise_id, _name in self._exercises
            if cleaned.get(f"{RESTRICTION_PREFIX}{exercise_id}")
        ]
        return cleaned
