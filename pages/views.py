from django.db import connection
from django.shortcuts import redirect, render

def home(request):
    account_id = request.session.get("AccountId")

    if account_id is None:
        return redirect("login")

    with connection.cursor() as cursor:
        cursor.execute(
            """
                SELECT AccountId, IsActive, Username
                FROM ACCOUNT
                WHERE AccountId = %s
                """,
            [account_id],
        )
        account = cursor.fetchone()

    if account is None or not account[1]:
        request.session.flush()
        return redirect("login")

    return render(request, "pages/home.html", {"account_username": account[2]})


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
                FROM MEMBER 
                JOIN PERSONAL_RECORD pr ON pr.MemberId = %s
                JOIN EXERCISE e ON e.ExerciseId
                WHERE pr.IsEstimated = %s  
                    AND e.IsActive = %s
                """
            ,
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
            JOIN ACCOUNT a on a.AccountId = %S
            """,
            [account_id],
        )
        return cursor.fetchone()

def display_weight_pr(personal_weight_records):
    print("")


def display_time_pr(personal_time_records):
    print("")
