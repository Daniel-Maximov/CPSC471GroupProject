import json
from urllib.parse import urlencode

from django.contrib.auth.hashers import make_password
from django.db import IntegrityError, connection, transaction
from django.http import JsonResponse
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils import timezone

from authentication.forms import CreateAdminForm, PRForm, CreateExerciseForm, EditExerciseForm, MOVEMENT_CATEGORIES
from pages.helper import display_pr, from_kg, to_kg
from pages.validation import validate_session_json, validate_goal_json, validate_constraint_json
from src.queries.accounts import (
    check_admin_is_active,
    check_member_is_active,
    get_account_summary,
    get_account_type,
    get_admin_id,
    get_member,
    insert_account,
    insert_admin,
)
from src.queries.exercises import (
    exercise_in_use,
    get_active_exercises,
    get_all_exercises,
    get_exercise,
    get_exercises_for_goal_type,
    insert_exercise,
    update_exercise,
)

from src.queries.goals import (
    IN_PROGRESS,
    STATUS_LABELS,
    get_exercise_for_goal,
    get_goals,
    insert_goal,
    mark_goals_failed,
)

from src.queries.constraints import (
    RESTRICTION_LABELS,
    SEVERITY_LABELS,
    count_active_exercises,
    get_constraints,
    get_excluded_exercise_ids,
    get_exercises_with_restrictions,
    get_restrictions_for_member,
    insert_constraint,
    insert_restrictions,
    resolve_constraint, get_exercise_warnings,
)

from src.queries.personal_records import get_personal_records
from src.queries.workouts import save_workout_session

# ---------------------------------------------------------------------------
# Admins
# ---------------------------------------------------------------------------

def add_admin(request):
    account_id = request.session.get("AccountId")
    if account_id is None or not check_admin_is_active(account_id):
        return redirect("login")

    form = CreateAdminForm(request.POST if request.method == "POST" else None)
    if request.method == "POST" and form.is_valid():
        data = form.cleaned_data
        with transaction.atomic(), connection.cursor() as cursor:
            new_account_id = insert_account(
                cursor,
                data["username"],
                data["first_name"],
                data["middle_name"] or None,
                data["last_name"],
                data["email"],
                make_password(data["password"]),
            )
            insert_admin(
                cursor,
                new_account_id,
                data["role"],
                data["permission_level"],
                timezone.localdate(),
            )
        return redirect("admin_home")

    return render(request, "accountlogin/create_admin.html", {"form": form})

# ---------------------------------------------------------------------------
# Personal records
# ---------------------------------------------------------------------------

def personal_records(request):
    account_id = request.session.get("AccountId")
    if account_id is None or not check_member_is_active(account_id):
        return redirect("login")

    member = get_member(account_id)
    if member is None:
        return redirect("login")

    form = PRForm(request.GET or None)
    chart_data = None

    if request.GET and form.is_valid():
        exercise_id = form.cleaned_data["exercise_id"]
        pr_type = form.cleaned_data["pr_type"]

        pr_records = get_personal_records(member[0], exercise_id, pr_type)
        chart_data = display_pr(pr_records, member[1], pr_type)

    return render(request, "pages/personrecord/pr.html", {
        "chart_data": chart_data,
        "form": form,
    })

# ---------------------------------------------------------------------------
# Workout sessions
# ---------------------------------------------------------------------------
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

    excluded = get_excluded_exercise_ids(member_id, timezone.localdate())
    if any(ex["exerciseId"] in excluded for ex in data["exercises"]):
        return JsonResponse(
            {"error": "One of these exercises is ruled out by your active health constraints."},
            status=400,
        )

    # 3. Save session, sets and new PRs in one transaction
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


def home(request):
    return _render_home(request)

def admin_home(request):
    return _render_home(request, require_admin=True)

def _render_home(request, require_admin=False):
    account_id = request.session.get("AccountId")
    if account_id is None:
        return redirect("login")

    summary = get_account_summary(account_id)
    if summary is None or not summary[0]:
        request.session.flush()
        return redirect("login")

    is_admin, is_member = get_account_type(account_id)

    if not is_admin and not is_member:
        return redirect("member_setup")
    if require_admin and not is_admin:
        return redirect("home")

    if is_admin and is_member:
        template = "pages/admin_member_home.html"
    elif is_admin:
        template = "pages/admin_home.html"
    else:
        template = "pages/member_home.html"

    return render(request, template, {"account_username": summary[1]})


# ---------------------------------------------------------------------------
# Goals
# ---------------------------------------------------------------------------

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

    member = get_member(account_id)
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

    with transaction.atomic(), connection.cursor() as cursor:
        goal_id = insert_goal(cursor, member_id, exercise_id, goal_type, target, metric,
                              today, deadline)

    # 4. Send the new goal back so the page can show it
    row = (goal_id, exercise_name, goal_type, target, metric, today, deadline, IN_PROGRESS)
    return JsonResponse({"goal": _goal_to_dict(row, units)}, status=201)

# ---------------------------------------------------------------------------
# Exercises
# ---------------------------------------------------------------------------

def create_exercise(request):
    account_id = request.session.get("AccountId")
    if account_id is None or not check_admin_is_active(account_id):
        return redirect("login")

    admin_id = get_admin_id(account_id)
    if admin_id is None:
        return redirect("login")

    form = CreateExerciseForm(request.POST if request.method == "POST" else None)

    if request.method == "POST" and form.is_valid():
        data = form.cleaned_data
        try:
            with transaction.atomic(), connection.cursor() as cursor:
                insert_exercise(
                    cursor,
                    data["name"],
                    data["movement_category"],
                    data["is_bodyweight"],
                    data["description"] or None,
                    admin_id,
                    timezone.localdate(),
                )
        except IntegrityError:
            form.add_error("name", "An exercise with this name already exists.")
        else:
            return redirect(f"{reverse('create_exercise')}?{urlencode({'created': data['name']})}")

    summary = get_account_summary(account_id)
    return render(request, "pages/exercise/create_exercises.html", {
        "form": form,
        "categories": MOVEMENT_CATEGORIES,
        "admin_username": summary[1] if summary else "",
        "created_name": request.GET.get("created"),
    })

def edit_exercise(request):
    account_id = request.session.get("AccountId")
    if account_id is None or not check_admin_is_active(account_id):
        return redirect("login")

    admin_id = get_admin_id(account_id)
    if admin_id is None:
        return redirect("login")

    selected, form, locked = None, None, False

    raw_id = request.GET.get("id")
    if raw_id and raw_id.isdigit():
        selected = get_exercise(int(raw_id))

    if selected:
        exercise_id = selected[0]
        locked = exercise_in_use(exercise_id)

        if request.method == "POST":
            post = request.POST.copy()
            if locked:
                post["is_bodyweight"] = "true" if selected[3] else "false"
            form = EditExerciseForm(post, exercise_id=exercise_id)

            if form.is_valid():
                data = form.cleaned_data
                try:
                    with transaction.atomic(), connection.cursor() as cursor:
                        update_exercise(
                            cursor,
                            exercise_id,
                            data["name"],
                            data["movement_category"],
                            data["is_bodyweight"],
                            data["description"] or None,
                            data["is_active"],
                            admin_id,
                        )
                except IntegrityError:
                    form.add_error("name", "An exercise with this name already exists.")
                else:
                    return redirect(f"{reverse('edit_exercise')}?{urlencode({'id': exercise_id, 'saved': 1})}")
        else:
            form = EditExerciseForm(
                initial={
                    "name": selected[1],
                    "is_bodyweight": "true" if selected[3] else "false",
                    "movement_category": selected[2],
                    "description": selected[4] or "",
                    "is_active": bool(selected[5]),
                },
                exercise_id=exercise_id,
            )

    summary = get_account_summary(account_id)
    return render(request, "pages/exercise/edit_exercises.html", {
        "exercises": get_all_exercises(),
        "selected": selected,
        "form": form,
        "locked": locked,
        "categories": MOVEMENT_CATEGORIES,
        "admin_username": summary[1] if summary else "",
        "saved": request.GET.get("saved") == "1",
    })

# ---------------------------------------------------------------------------
# Health constraints
# ---------------------------------------------------------------------------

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
         movement_limitation, onset_date, resolution_date, severity, notes) = row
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
            "isActive": resolution_date is None or resolution_date > today,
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
    return JsonResponse({"id": constraint_id, "expectedResolutionDate": today.isoformat()})