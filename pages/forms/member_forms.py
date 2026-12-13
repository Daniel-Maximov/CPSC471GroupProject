from decimal import ROUND_HALF_UP, Decimal

from django import forms
from django.utils import timezone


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