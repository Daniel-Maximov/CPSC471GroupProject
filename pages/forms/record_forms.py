from django import forms

from src.queries.exercises import get_exercise_choices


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