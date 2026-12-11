from django.shortcuts import redirect, render
from django.views.decorators.http import require_POST

from pages.constraint_forms import HealthConstraintForm
from pages.constraint_queries import (
    create_health_constraint,
    get_exercises_with_restrictions,
    get_member_constraints,
    resolve_health_constraint,
)
from src.queries import check_member_is_active, get_member


def _current_member_id(request):
    """The logged-in member's MEMBER.Id, or None if not logged in as an active member."""
    account_id = request.session.get("AccountId")
    if account_id is None or not check_member_is_active(account_id):
        return None
    member = get_member(account_id)
    return member[0] if member else None


def health_constraints(request):
    member_id = _current_member_id(request)
    if member_id is None:
        return redirect("login")

    constraints = get_member_constraints(member_id)

    # Constraint-aware exercise browser: every active exercise, grouped.
    groups = {"safe": [], "modify": [], "avoid": []}
    for exercise_id, name, category, _is_bodyweight, description, restriction in \
            get_exercises_with_restrictions(member_id):
        entry = {"name": name, "category": category, "description": description}
        if restriction == "EXCLUDED":
            groups["avoid"].append(entry)
        elif restriction == "MODIFIED":
            groups["modify"].append(entry)
        else:
            groups["safe"].append(entry)

    return render(request, "pages/constraints/health_constraints.html", {
        "active_constraints": [c for c in constraints if c["is_active"]],
        "resolved_constraints": [c for c in constraints if not c["is_active"]],
        "exercise_groups": groups,
    })


def add_health_constraint(request):
    member_id = _current_member_id(request)
    if member_id is None:
        return redirect("login")

    form = HealthConstraintForm(request.POST if request.method == "POST" else None)
    if request.method == "POST" and form.is_valid():
        create_health_constraint(member_id, form.cleaned_data)
        return redirect("health_constraints")

    return render(request, "pages/constraints/add_health_constraint.html", {"form": form})


@require_POST
def resolve_constraint(request, constraint_id):
    member_id = _current_member_id(request)
    if member_id is None:
        return redirect("login")

    resolve_health_constraint(member_id, constraint_id)
    return redirect("health_constraints")
