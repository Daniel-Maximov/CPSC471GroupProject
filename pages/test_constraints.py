from datetime import date, timedelta
from unittest.mock import patch

from django.test import SimpleTestCase
from django.urls import reverse

from pages.constraint_forms import HealthConstraintForm

REGIONS = [(13, "Lower Body › Leg › Knee")]
EXERCISES = [(1, "Back Squat"), (2, "Seated Dumbbell Press")]


def make_form(**overrides):
    data = {
        "onset_date": (date.today() - timedelta(days=7)).isoformat(),
        "expected_resolution_date": "",
        "severity_level": "3",
        "notes": "",
        "movement_limitation": "",
        "psychological_description": "",
    }
    data.update(overrides)
    with patch("pages.constraint_forms.get_body_regions", return_value=REGIONS), \
         patch("pages.constraint_forms.get_exercise_query", return_value=EXERCISES):
        form = HealthConstraintForm(data)
        form.is_valid()
    return form


class HealthConstraintFormTests(SimpleTestCase):
    def test_needs_at_least_one_kind(self):
        form = make_form()
        self.assertFalse(form.is_valid())
        self.assertIn("at least one kind", str(form.non_field_errors()))

    def test_physical_needs_a_region(self):
        form = make_form(is_structural="on")
        self.assertIn("region_id", form.errors)

    def test_psychological_needs_a_type(self):
        form = make_form(is_psychological="on")
        self.assertIn("psychological_types", form.errors)

    def test_resolution_cannot_be_before_onset(self):
        form = make_form(
            is_structural="on",
            region_id="13",
            onset_date="2026-11-10",
            expected_resolution_date="2026-11-01",
        )
        self.assertIn("expected_resolution_date", form.errors)

    def test_valid_physical_constraint_collects_restrictions(self):
        form = make_form(
            is_structural="on",
            region_id="13",
            restrict_1="MODIFIED",
            restrict_2="",
            psychological_types=["INTERPERSONAL"],   # ignored: psychological box not ticked
        )
        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(form.cleaned_data["region_id"], 13)
        self.assertEqual(form.cleaned_data["restrictions"], [(1, "MODIFIED")])
        self.assertEqual(form.cleaned_data["psychological_types"], [])

    def test_both_kinds_together(self):
        form = make_form(
            is_structural="on",
            region_id="13",
            is_psychological="on",
            psychological_types=["INTRAPERSONAL", "INTERPERSONAL"],
        )
        self.assertTrue(form.is_valid(), form.errors)


class ResolveConstraintViewTests(SimpleTestCase):
    def test_resolve_only_accepts_post(self):
        response = self.client.get(reverse("resolve_health_constraint", args=[1]))
        self.assertEqual(response.status_code, 405)
