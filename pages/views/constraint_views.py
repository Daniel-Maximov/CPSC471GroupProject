import json

from django.db import connection, transaction
from django.http import JsonResponse
from django.shortcuts import redirect, render
from django.utils import timezone
from datetime import timedelta

from pages.validation import validate_constraint_json
from src.queries.accounts import check_member_is_active, get_member
from src.queries.constraints import (
    RESTRICTION_LABELS,
    SEVERITY_LABELS,
    count_active_exercises,
    get_constraints,
    get_restrictions_for_member,
    insert_constraint,
    insert_restrictions,
    resolve_constraint,
)
from src.queries.exercises import get_active_exercises


def _member_or_none(request):
    account_id = request.session.get("AccountId")
    if account_id is None or not check_member_is_active(account_id):
        return None
    return get_member(account_id)


def _constraints_for_member(member_id, today):
    restrictions = {}
    for constraint_id, exercise_id, exercise_name, level in get_restrictions_for_member(member_id):
        restrictions.setdefault(constraint_id, []).append({
            "exerciseId": exercise_id,
            "exerciseName": exercise_name,
            "restrictionLevel": level,
            "restrictionLabel": RESTRICTION_LABELS.get(level, str(level)),
        })

    result = []
    for row in get_constraints(member_id, today):
        (constraint_id, is_structural, is_psychological, is_intrapersonal, is_interpersonal,
         movement_limitation, onset_date, resolution_date, severity, notes, is_active) = row
        result.append({
            "id": constraint_id,
            "isStructural": bool(is_structural),
            "isPsychological": bool(is_psychological),
            "isIntrapersonal": bool(is_intrapersonal),
            "isInterpersonal": bool(is_interpersonal),
            "movementLimitation": movement_limitation,
            "onsetDate": onset_date.isoformat(),
            "expectedResolutionDate": resolution_date.isoformat() if resolution_date else None,
            "severityLevel": severity,
            "severityLabel": SEVERITY_LABELS.get(severity, str(severity)),
            "notes": notes,
            "isResolved": not is_active,
            "isActive": bool(is_active) and (resolution_date is None or resolution_date > today),
            "restrictions": restrictions.get(constraint_id, []),
        })
    return result


def health_constraints(request):
    member = _member_or_none(request)
    if member is None:
        return redirect("login")

    today = timezone.localdate()
    return render(request, "pages/constraint/health_constraint.html", {
        # Catalogue for "Add exercise": [Id, Name, MovementCategory, IsBodyWeight]
        "exercises": [[e[0], e[1], e[2], bool(e[3])] for e in get_active_exercises()],
        "saved_constraints": _constraints_for_member(member[0], today),
        "min_resolution_date": (today + timedelta(days=1)).isoformat(),
    })


def submit_health_constraint(request):
    if request.method != "POST":
        return JsonResponse({"error": "POST required."}, status=405)

    member = _member_or_none(request)
    if member is None:
        return JsonResponse({"error": "Please log in again."}, status=401)
    member_id = member[0]

    # 1. Is the data valid?
    today = timezone.localdate()
    try:
        data = json.loads(request.body)
        clean = validate_constraint_json(data, today)
    except (json.JSONDecodeError, ValueError) as err:
        return JsonResponse({"error": str(err)}, status=400)

    # 2. Every affected exercise must be a real, active exercise
    exercise_ids = [exercise_id for exercise_id, _ in clean["restrictions"]]
    if count_active_exercises(exercise_ids) != len(exercise_ids):
        return JsonResponse({"error": "One of the exercises is no longer available."}, status=400)

    # 3. Save the constraint and its affected exercises together
    with transaction.atomic(), connection.cursor() as cursor:
        constraint_id = insert_constraint(
            cursor,
            member_id,
            clean["is_structural"],
            clean["is_psychological"],
            clean["is_intrapersonal"],
            clean["is_interpersonal"],
            clean["movement_limitation"],
            clean["onset_date"],
            clean["expected_resolution_date"],
            clean["severity_level"],
            clean["notes"],
        )
        insert_restrictions(cursor, constraint_id, clean["restrictions"])

    # 4. Send the saved constraint back so the page can show it
    saved = next(c for c in _constraints_for_member(member_id, today) if c["id"] == constraint_id)
    return JsonResponse({"constraint": saved}, status=201)


def resolve_health_constraint(request, constraint_id):
    if request.method != "POST":
        return JsonResponse({"error": "POST required."}, status=405)

    member = _member_or_none(request)
    if member is None:
        return JsonResponse({"error": "Please log in again."}, status=401)

    today = timezone.localdate()
    with transaction.atomic(), connection.cursor() as cursor:
        changed = resolve_constraint(cursor, constraint_id, member[0], today)

    if not changed:
        return JsonResponse({"error": "That constraint is not active or doesn't exist."}, status=404)
    return JsonResponse({"id": constraint_id})