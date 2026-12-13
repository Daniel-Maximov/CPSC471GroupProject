import json

from django.db import connection
from django.http import JsonResponse
from django.shortcuts import redirect, render
from django.utils import timezone

from pages.helper import from_kg, to_kg
from pages.validation import validate_goal_json
from src.queries.accounts import check_member_is_active, get_member
from src.queries.exercises import get_exercises_for_goal_type
from src.queries.goals import (
    IN_PROGRESS,
    STATUS_LABELS,
    get_exercise_for_goal,
    get_goals,
    insert_goal,
    mark_goals_failed,
)


def _goal_to_dict(row, units):
    goal_id, exercise_name, goal_type, target, metric, created, deadline, status = row
    is_kg = metric == "KG"
    return {
        "id": goal_id,
        "exerciseName": exercise_name,
        "goalType": goal_type,
        "targetValue": float(from_kg(target, units)) if is_kg else float(target),
        "unit": units if is_kg else "s",
        "dateCreated": created.isoformat(),
        "deadline": deadline.isoformat(),
        "status": status,
        "statusLabel": STATUS_LABELS.get(status, status),
    }


def goals(request):
    account_id = request.session.get("AccountId")
    if account_id is None or not check_member_is_active(account_id):
        return redirect("login")

    member = get_member(account_id)                    # (MEMBER.Id, PreferredUnits)
    if member is None:
        return redirect("login")
    units = member[1] if member[1] in ("kg", "lbs") else "kg"

    # Goals past their deadline become FAILED before they're shown
    with connection.cursor() as cursor:
        mark_goals_failed(cursor, member[0], timezone.localdate())

    return render(request, "pages/goal/goal.html", {
        "weight_exercises": get_exercises_for_goal_type(False),
        "time_exercises": get_exercises_for_goal_type(True),
        "preferred_units": units,
        "saved_goals": [_goal_to_dict(row, units) for row in get_goals(member[0])],
    })


def create_goal(request):
    if request.method != "POST":
        return JsonResponse({"error": "POST required."}, status=405)

    account_id = request.session.get("AccountId")
    if account_id is None or not check_member_is_active(account_id):
        return JsonResponse({"error": "Please log in again."}, status=401)

    member = get_member(account_id)
    if member is None:
        return JsonResponse({"error": "Please log in again."}, status=401)
    member_id = member[0]
    units = member[1] if member[1] in ("kg", "lbs") else "kg"

    # 1. Is the data valid? (also checks the deadline isn't in the past)
    today = timezone.localdate()
    try:
        data = json.loads(request.body)
        exercise_id, goal_type, raw_target, deadline = validate_goal_json(data, today)
    except (json.JSONDecodeError, ValueError) as err:
        return JsonResponse({"error": str(err)}, status=400)

    # 2. Does the exercise exist and match the goal type?
    exercise = get_exercise_for_goal(exercise_id)          # (is_bodyweight, name)
    if exercise is None:
        return JsonResponse({"error": "That exercise is not available."}, status=400)
    is_bodyweight, exercise_name = exercise

    if (goal_type == "WEIGHT") == is_bodyweight:
        return JsonResponse({"error": "Goal type doesn't match the exercise."}, status=400)

    # 3. Store weight in kg, time in seconds
    if goal_type == "WEIGHT":
        target, metric = to_kg(raw_target, units), "KG"
    else:
        target, metric = raw_target, "SECONDS"

    with connection.cursor() as cursor:
        goal_id = insert_goal(cursor, member_id, exercise_id, goal_type, target, metric,
                              today, deadline)

    # 4. Send the new goal back so the page can show it
    row = (goal_id, exercise_name, goal_type, target, metric, today, deadline, IN_PROGRESS)
    return JsonResponse({"goal": _goal_to_dict(row, units)}, status=201)