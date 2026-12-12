import json
from urllib.parse import urlencode

from django.contrib.auth.hashers import make_password
from django.db import IntegrityError, connection, transaction
from django.http import JsonResponse
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils import timezone

from authentication.forms import CreateAdminForm, PRForm, CreateExerciseForm, EditExerciseForm, MOVEMENT_CATEGORIES
from pages.helper import display_pr
from pages.validation import validate_session_json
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

def workout_session(request):
    account_id = request.session.get("AccountId")
    if account_id is None or not check_member_is_active(account_id):
        return redirect("login")

    member = get_member(account_id)                    # (MEMBER.Id, PreferredUnits)
    if member is None:
        return redirect("login")
    units = member[1] if member[1] in ("kg", "lbs") else "kg"

    return render(request, "pages/workoutsession/workout_session.html", {
        "exercises": get_active_exercises(),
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

    # 3. Save session, sets and new PRs in one transaction
    try:
        session_id, new_prs = save_workout_session(member_id, data, units)
    except IntegrityError:
        return JsonResponse({"error": "One of the exercises no longer exists."}, status=400)

    # 4. Tell the browser what happened
    return JsonResponse({"sessionId": session_id, "newPersonalRecords": new_prs}, status=201)


def home(request):
    return _render_home(request)

def admin_home(request):
    return _render_home(request, require_admin=True)

def _render_home(request, require_admin=False):
    account_id = request.session.get("AccountId")
    if account_id is None:
        return redirect("login")

    summary = get_account_summary(account_id)          # (is_active, username, is_admin)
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

def goals(request):
    account_id = request.session.get("AccountId")
    if account_id is None or not check_member_is_active(account_id):
        return redirect("login")

    member = get_member(account_id)
    if member is None:
        return redirect("login")
    units = member[1] if member[1] in ("kg", "lbs") else "kg"

    return render(request, "pages/goal/goal.html", {
        "weight_exercises": get_exercises_for_goal_type(False),
        "time_exercises": get_exercises_for_goal_type(True),
        "preferred_units": units,
    })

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
        selected = get_exercise(int(raw_id))   # (Id, Name, Category, IsBodyWeight, Description, IsActive)

    if selected:
        exercise_id = selected[0]
        locked = exercise_in_use(exercise_id)

        if request.method == "POST":
            post = request.POST.copy()
            if locked:
                # Disabled radios aren't submitted, so keep the stored value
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