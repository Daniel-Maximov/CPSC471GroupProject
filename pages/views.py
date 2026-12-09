import decimal

from django.db import connection, transaction
from django.shortcuts import redirect, render
from django.utils import timezone

from src.queries import (
    create_account_query,
    create_admin,
    check_admin_is_active,
    check_member_is_active, get_member,
)
from django.contrib.auth.hashers import make_password, check_password
from authentication.forms import CreateAccountForm, CreateAdminForm, PRForm


def home(request):
    return _render_home(request)


def admin_home(request):
    return _render_home(request, require_admin=True)


def workout_session(request):
    account_id = request.session.get("AccountId")
    if account_id is None or not check_member_is_active(account_id):
        return redirect("login")

    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT Id, Name, MovementCategory, IsBodyWeight, Description
            FROM EXERCISE
            WHERE IsActive = TRUE
            ORDER BY Name
            """
        )
        exercises = cursor.fetchall()

    return render(request, "pages/workoutsession/workout_session.html", {"exercises": exercises})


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
                  AND pr.IsEstimated = %s
                  AND e.IsActive = %s
                ORDER BY
                pr.DateAchieved
                """,
                [member[0], exerciseId, PRType, False, True],
            )
            pr_records = cursor.fetchall()
            chart_data = display_pr(pr_records, member[1], PRType)

    return render(
        request,
        "pages/personrecord/pr.html",
        {"chart_data": chart_data, "form": form},
    )



def display_pr(pr_record, member_preferred_units, PRType):
    if not pr_record:
        return {}

    conversion_factor = 1.0
    y_axis_label = ""

    if (member_preferred_units not in ("kg", "lbs")):
        member_preferred_units = "kg"

    if (member_preferred_units == "lbs" and PRType == "WEIGHT_PR"):
        conversion_factor = 2.2046226218
        y_axis_label = "Weight (lbs)"

    if (member_preferred_units == "kg" and PRType == "WEIGHT_PR"):
        conversion_factor = 1.0
        y_axis_label = "Weight (kg)"

    if (PRType == "TIME_PR"):
        conversion_factor = 1.0
        y_axis_label = "Time (s)"

    y_axis = []
    for row in pr_record:
        y_axis.append(float(row[0]) * conversion_factor)

    x_axis = []
    for row in pr_record:
        x_axis.append(row[1].isoformat())

    chart_date = {
        "x_axis": x_axis,
        "y_axis": y_axis,
        "x_label" : "Date",
        "y_label": y_axis_label,
    }

    return chart_date
