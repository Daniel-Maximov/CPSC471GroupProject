import json
from collections import defaultdict

from django.contrib.auth.hashers import make_password
from django.db import IntegrityError, connection, transaction
from django.http import JsonResponse
from django.shortcuts import redirect, render
from django.utils import timezone

from authentication.forms import CreateAdminForm, PRForm
from pages.helper import display_pr, to_db_datetime, pr_candidate, to_kg
from pages.validation import validate_session_json
from src.queries import (
    create_account_query,
    create_admin,
    check_admin_is_active,
    check_member_is_active,
    get_member,
    get_active_exercises,
)
from pages.constraint_queries import get_exercises_with_restrictions, get_excluded_exercise_ids

def home(request):
    return _render_home(request)

def admin_home(request):
    return _render_home(request, require_admin=True)

def submit_workout_session(request):
    """Receive the finished session as JSON and save it (session, sets, new PRs)."""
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

    # 2. Is the data valid?
    try:
        data = json.loads(request.body)
        validate_session_json(data)
    except (json.JSONDecodeError, ValueError) as err:
        return JsonResponse({"error": str(err)}, status=400)

# Health constraints: refuse exercises the member should avoid right now
    excluded = get_excluded_exercise_ids(member_id)
    if any(int(ex["exerciseId"]) in excluded for ex in data["exercises"]):
        return JsonResponse(
            {"error": "One of these exercises is ruled out by your active health constraints."},
            status=400,
        )
   
    # 3. Save session, sets and new PRs in one transaction
    try:
        session_id, new_prs = save_workout_session(member_id, data, units)
    except IntegrityError:
        return JsonResponse({"error": "One of the exercises no longer exists."}, status=400)

    # 4. Tell the browser what happened
    return JsonResponse({"sessionId": session_id, "newPersonalRecords": new_prs}, status=201)

def workout_session(request):
    account_id = request.session.get("AccountId")
    if account_id is None or not check_member_is_active(account_id):
        return redirect("login")

    member = get_member(account_id)
    if member is None:
        return redirect("login")
    units = member[1] if member[1] in ("kg", "lbs") else "kg"

    return render(request, "pages/workoutsession/workout_session.html", {
        "exercises": get_exercises_with_restrictions(member[0]),
        "preferred_units": units,
    })

def add_admin(request):
    account_id = request.session.get("AccountId")
    if account_id is None or not check_admin_is_active(account_id):
        return redirect("login")

    form = CreateAdminForm(request.POST if request.method == "POST" else None)
    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            with connection.cursor() as cursor:
                cursor.execute(
                    create_account_query(),
                    [
                                form.cleaned_data["username"],
                                form.cleaned_data["first_name"],
                                form.cleaned_data["middle_name"] or None,
                                form.cleaned_data["last_name"],
                                form.cleaned_data["email"],
                                make_password(form.cleaned_data["password"]),
                            ],
                )

                cursor.execute(
                    create_admin(),
                        [
                            cursor.lastrowid,
                            form.cleaned_data["role"],
                            form.cleaned_data["permission_level"],
                            timezone.localdate()
                        ]
                )

            return redirect("admin_home")
    return render(request, "accountlogin/create_admin.html", {"form": form})


def _render_home(request, require_admin=False):
    account_id = request.session.get("AccountId")

    if account_id is None:
        return redirect("login")

    with connection.cursor() as cursor:
        cursor.execute(
            """
                SELECT a.AccountId, a.IsActive, a.Username, ad.Id
                FROM ACCOUNT a
                LEFT JOIN ADMIN ad ON ad.AccountId = a.AccountId
                WHERE a.AccountId = %s
                """,
            [account_id],
        )
        account = cursor.fetchone()

    if account is None or not account[1]:
        request.session.flush()
        return redirect("login")

    is_admin = account[3] is not None
    if require_admin and not is_admin:
        return redirect("home")

    template = "pages/admin_home.html" if is_admin else "pages/member_home.html"
    return render(
        request,
        template,
        {"account_username": account[2]},
    )


def personal_records(request):
    account_id = request.session.get("AccountId")
    if account_id is None or not check_member_is_active(account_id):
        return redirect("login")

    member = get_member(account_id)

    if (member is None):
        return redirect("login")

    form = PRForm(request.GET or None)
    chart_data = None

    if request.GET and form.is_valid():
        data = form.cleaned_data

        exerciseId = data["exercise_id"]
        PRType = data["pr_type"]

        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT pr.Value, pr.DateAchieved, pr.RecordType
                FROM PERSONAL_RECORD pr
                JOIN EXERCISE e ON e.Id = pr.ExerciseId
                WHERE pr.MemberId = %s
                  AND e.Id = %s
                  AND pr.RecordType = %s
                  AND pr.IsEstimated = FALSE
                  AND pr.IsActive = TRUE
                  AND e.IsActive = TRUE
                ORDER BY
                pr.DateAchieved
                """,
                [member[0], exerciseId, PRType],
            )
            pr_records = cursor.fetchall()
            chart_data = display_pr(pr_records, member[1], PRType)

    return render(
        request,
        "pages/personrecord/pr.html",
        {"chart_data": chart_data, "form": form},
    )

def _member_id(request):
    account_id = request.session.get("AccountId")
    if account_id is None or not check_member_is_active(account_id):
        return None
    member = get_member(account_id)
    return member[0] if member else None

def save_workout_session(member_id, session_json, units = "kg"):
    with transaction.atomic(), connection.cursor() as cursor:
        session_id = insert_workout_session(cursor, member_id, session_json)
        saved_sets = insert_set_logs(cursor, session_id, session_json["exercises"], units)
        new_prs = record_personal_records(cursor, member_id, saved_sets)
    return session_id, new_prs

def insert_workout_session(cursor, member_id, session_json):
    cursor.execute(
        "INSERT INTO `WORKOUT_SESSION` (`MemberId`, `StartedAt`, `EndedAt`, `Notes`) "
        "VALUES (%s, %s, %s, %s)",
        [
            member_id,
            to_db_datetime(session_json["startedAt"]),
            to_db_datetime(session_json["endedAt"]),
            (session_json.get("notes") or "").strip()[:500] or None,
        ],
    )
    return cursor.lastrowid

def insert_set_logs(cursor, session_id, exercises_json, units="kg"):

    saved = []
    set_number = defaultdict(int)

    for ex in exercises_json:
        exercise_id = int(ex["exerciseId"])
        for s in ex["sets"]:
            set_number[exercise_id] += 1
            reps = int(s["reps"])
            weight = to_kg(s["weight"], units)          # None for bodyweight
            started = to_db_datetime(s["startedAt"])
            ended = to_db_datetime(s["endedAt"])

            cursor.execute(
                "INSERT INTO `SET_LOG` (`SessionId`, `ExerciseId`, `SetNumber`, `Reps`, `Weight`, "
                "`StartedAt`, `EndedAt`) VALUES (%s, %s, %s, %s, %s, %s, %s)",
                [session_id, exercise_id, set_number[exercise_id], reps, weight, started, ended],
            )
            saved.append({
                "id": cursor.lastrowid,                 # new SET_LOG.Id → DerivedFromSetId
                "exercise_id": exercise_id,
                "reps": reps,
                "weight": weight,                       # kg, so PRs are stored in kg
                "started_at": started,
                "ended_at": ended,
            })

    return saved

def _current_best(cursor, member_id, exercise_id, record_type):
    cursor.execute(
        "SELECT MAX(`Value`) FROM `PERSONAL_RECORD` "
        "WHERE `MemberId` = %s AND `ExerciseId` = %s AND `RecordType` = %s "
        "AND `IsActive` = TRUE AND `IsEstimated` = FALSE",
        [member_id, exercise_id, record_type],
    )
    return cursor.fetchone()[0]

def record_personal_records(cursor, member_id, saved_sets):
    best = {}
    new_prs = []

    for s in saved_sets:
        candidate = pr_candidate(s)
        if candidate is None:
            continue
        record_type, value, is_estimated, source_reps = candidate

        key = (s["exercise_id"], record_type)
        if key not in best:
            best[key] = _current_best(cursor, member_id, s["exercise_id"], record_type)
        if best[key] is not None and value <= best[key]:
            continue

        cursor.execute(
            "INSERT INTO `PERSONAL_RECORD` (`MemberId`, `ExerciseId`, `RecordType`, `Value`, "
            "`DateAchieved`, `SourceReps`, `IsEstimated`, `DerivedFromSetId`, `IsActive`) "
            "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, TRUE)",
            [member_id, s["exercise_id"], record_type, value,
             s["ended_at"].date(), source_reps, is_estimated, s["id"]],
        )
        best[key] = value
        new_prs.append({"exerciseId": s["exercise_id"], "recordType": record_type,
                        "value": float(value)})

    return new_prs

