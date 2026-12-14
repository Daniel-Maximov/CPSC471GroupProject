import json

from django.db import IntegrityError
from django.http import JsonResponse
from django.shortcuts import redirect, render
from django.utils import timezone

from pages.helper import from_kg, local_datetime
from pages.validation import validate_session_json
from src.queries.accounts import check_member_is_active, get_member
from src.queries.constraints import (
    get_excluded_exercise_ids,
    get_exercise_warnings,
    get_exercises_with_restrictions,
)

from src.queries.workouts import get_workout_history, save_workout_session


def _warning_label(w):
    flags = [name for name, on in (
        ("Structural", w["isStructural"]),
        ("Intrapersonal", w["isIntrapersonal"]),
        ("Interpersonal", w["isInterpersonal"]),
    ) if on]
    label = f"Modify · {w['severityLevel']} {w['severityLabel']}"
    return f"{label} · {', '.join(flags)}" if flags else label


def workout_session(request):
    account_id = request.session.get("AccountId")
    if account_id is None or not check_member_is_active(account_id):
        return redirect("login")

    member = get_member(account_id)                    # (MEMBER.Id, PreferredUnits)
    if member is None:
        return redirect("login")
    units = member[1] if member[1] in ("kg", "lbs") else "kg"

    today = timezone.localdate()
    warnings = get_exercise_warnings(member[0], today)

    # Each exercise: (Id, Name, Category, IsBodyWeight, Description, WarningLabel or None)
    exercises = [
        (*e, _warning_label(warnings[e[0]]) if e[0] in warnings else None)
        for e in get_exercises_with_restrictions(member[0], today)
    ]

    return render(request, "pages/workoutsession/workout_session.html", {
        "exercises": exercises,
        "preferred_units": units,
    })


def submit_workout_session(request):
    if request.method != "POST":
        return JsonResponse({"error": "POST required."}, status=405)

    # 1. Who is submitting?
    account_id = request.session.get("AccountId")
    if account_id is None or not check_member_is_active(account_id):
        return JsonResponse({"error": "Please log in again."}, status=401)

    member = get_member(account_id)
    if member is None:
        return JsonResponse({"error": "Please log in again."}, status=401)

    member_id = member[0]
    units = member[1] if member[1] in ("kg", "lbs") else "kg"

    # 2. Is the data valid?
    try:
        data = json.loads(request.body)
        validate_session_json(data)
    except (json.JSONDecodeError, ValueError) as err:
        return JsonResponse({"error": str(err)}, status=400)

    # Health constraints: refuse exercises the member should avoid right now
    excluded = get_excluded_exercise_ids(member_id, timezone.localdate())
    if any(ex["exerciseId"] in excluded for ex in data["exercises"]):
        return JsonResponse(
            {"error": "One of these exercises is ruled out by your active health constraints."},
            status=400,
        )

    # 3. Save session, sets, new PRs and goal progress in one transaction
    try:
        session_id, new_prs, achieved_goals = save_workout_session(member_id, data, units)
    except IntegrityError:
        return JsonResponse({"error": "One of the exercises no longer exists."}, status=400)

    # Goal values come back in kg; show them in the member's units
    for goal in achieved_goals:
        if goal["goalType"] == "WEIGHT":
            goal["value"] = float(from_kg(goal["value"], units))

    # 4. Tell the browser what happened
    return JsonResponse({
        "sessionId": session_id,
        "newPersonalRecords": new_prs,
        "achievedGoals": achieved_goals,
    }, status=201)

def workout_history(request):
    account_id = request.session.get("AccountId")
    if account_id is None or not check_member_is_active(account_id):
        return redirect("login")

    member = get_member(account_id)                    # (MEMBER.Id, PreferredUnits)
    if member is None:
        return redirect("login")
    units = member[1] if member[1] in ("kg", "lbs") else "kg"

    # Group the flat rows into sessions → exercises → sets
    sessions = {}
    for (session_id, session_start, session_end, notes,
         exercise_name, is_bodyweight, set_number, reps, weight, set_start, set_end) in get_workout_history(member[0]):
        session = sessions.get(session_id)
        if session is None:
            session = sessions[session_id] = {
                "started": local_datetime(session_start),
                "minutes": max(1, round((session_end - session_start).total_seconds() / 60)),
                "notes": notes,
                "exercises": {},
            }
        exercise = session["exercises"].setdefault(
            exercise_name, {"is_bodyweight": bool(is_bodyweight), "sets": []}
        )
        exercise["sets"].append({
            "number": set_number,
            "reps": reps,
            "weight": from_kg(weight, units),          # None for bodyweight sets
            "seconds": (set_end - set_start).total_seconds(),
        })

    return render(request, "pages/workoutsession/workout_history.html", {
        "sessions": list(sessions.values()),
        "units": units,
    })