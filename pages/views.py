from django.db import connection, transaction
from django.shortcuts import redirect, render
from django.utils import timezone

from src.queries import create_account_query, create_admin, check_admin_is_active
from django.contrib.auth.hashers import make_password, check_password
from authentication.forms import CreateAccountForm, CreateAdminForm


def home(request):
    return _render_home(request)


def admin_home(request):
    return _render_home(request, require_admin=True)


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
    if account_id is None:
        return redirect("login")

    member = get_member(account_id)
    # TODO User selects exercise
    exercise = "pushups"

    with connection.cursor() as cursor:
        cursor.execute(
            """
                SELECT Name, Value, DateAchieved, IsEstimated, DerivedFromSetId, RecordType
                FROM MEMBER m
                JOIN PERSONAL_RECORD pr ON pr.MemberId = m.Id
                JOIN EXERCISE e ON e.ExerciseId = pr.ExerciseId
                WHERE m.Id = %s
                    AND e.Name = %s
                    AND pr.IsEstimated = %s
                    AND e.IsActive = %s
                """,
            [member[0], exercise, False, True],
        )
        personal_records = cursor.fetchall()
        display_weight_pr([row for row in personal_records if row[5] == "WEIGHT_PR"])
        display_time_pr([row for row in personal_records if row[5] == "TIME_PR"])

    return render(request, "personrecord/pr.html")

def get_member(account_id):
    with connection.cursor() as cursor:
        cursor.execute(
        """
            SELECT m.Id, m.PreferredUnits
            FROM MEMBER m
            JOIN ACCOUNT a on a.AccountId = %s
            """,
            [account_id],
        )
        return cursor.fetchone()

def display_weight_pr(personal_weight_records):
    print("")


def display_time_pr(personal_time_records):
    print("")
