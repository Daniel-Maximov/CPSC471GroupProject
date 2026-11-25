from pages import exercise_views
from django.db import connection
from django.shortcuts import render, redirect


def exercise_catalogue(request):
    if request.session.get("AccountId") is None:
        return redirect("login")

    search = request.GET.get("search", "").strip()

    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT Id, Name, MovementCategory,
                   IsBodyWeight, Description
            FROM EXERCISE
            WHERE IsActive = TRUE
              AND Name LIKE %s
            ORDER BY Name
            """,
            ["%" + search + "%"],
        )
        exercises = cursor.fetchall()

    return render(request, "exercises/catalogue.html", {
        "exercises": exercises,
        "search": search,
    })


def get_admin_id(request):
    account_id = request.session.get("AccountId")

    if account_id is None:
        return None

    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT a.Id
            FROM ADMIN a
            JOIN ACCOUNT ac ON a.AccountId = ac.AccountId
            WHERE a.AccountId = %s
              AND ac.IsActive = TRUE
            """,
            [account_id],
        )
        admin = cursor.fetchone()

    return admin[0] if admin else None


def manage_exercises(request):
    admin_id = get_admin_id(request)

    if admin_id is None:
        return redirect("home")

    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT e.Id, e.Name, e.MovementCategory,
                   e.IsBodyWeight, e.Description,
                   e.IsActive, e.DateAdded,
                   a.Firstname, a.Lastname
            FROM EXERCISE e
            JOIN ADMIN ad ON e.MaintainedBy = ad.Id
            JOIN ACCOUNT a ON ad.AccountId = a.AccountId
            ORDER BY e.Name
            """
        )
        exercises = cursor.fetchall()

    return render(request, "exercises/manage.html", {
        "exercises": exercises,
    })


def add_exercise(request):
    admin_id = get_admin_id(request)

    if admin_id is None:
        return redirect("home")

    if request.method == "POST":
        name = request.POST.get("name", "").strip()
        category = request.POST.get("category", "").strip()
        description = request.POST.get("description", "")
        bodyweight = "bodyweight" in request.POST

        if not name or not category or len(name) > 100 or len(category) > 50 or len(description) > 255:
            return render(request, "exercises/form.html", {
                "error": "Please enter valid exercise details.",
            }, status=400)

        with connection.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO EXERCISE
                (Name, MovementCategory, Description,
                 IsBodyWeight, MaintainedBy)
                VALUES (%s, %s, %s, %s, %s)
                """,
                [name, category, description,
                 bodyweight, admin_id],
            )

        return redirect("manage_exercises")

    return render(request, "exercises/form.html")


def edit_exercise(request, exercise_id):
    if get_admin_id(request) is None:
        return redirect("home")

    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT Id, Name, MovementCategory,
                   Description, IsBodyWeight
            FROM EXERCISE
            WHERE Id = %s
            """,
            [exercise_id],
        )
        exercise = cursor.fetchone()

    if exercise is None:
        return redirect("manage_exercises")

    if request.method == "POST":
        name = request.POST.get("name", "").strip()
        category = request.POST.get("category", "").strip()
        description = request.POST.get("description", "")
        bodyweight = "bodyweight" in request.POST

        if not name or not category or len(name) > 100 or len(category) > 50 or len(description) > 255:
            return render(request, "exercises/form.html", {
                "exercise": exercise,
                "error": "Please enter valid exercise details.",
            }, status=400)

        with connection.cursor() as cursor:
            cursor.execute(
                """
                UPDATE EXERCISE
                SET Name = %s,
                    MovementCategory = %s,
                    Description = %s,
                    IsBodyWeight = %s
                WHERE Id = %s
                """,
                [name, category, description,
                 bodyweight, exercise_id],
            )

        return redirect("manage_exercises")

    return render(request, "exercises/form.html", {
        "exercise": exercise,
    })


def toggle_exercise(request, exercise_id):
    if get_admin_id(request) is None:
        return redirect("home")

    if request.method == "POST":
        with connection.cursor() as cursor:
            cursor.execute(
                """
                UPDATE EXERCISE
                SET IsActive = NOT IsActive
                WHERE Id = %s
                """,
                [exercise_id],
            )

    return redirect("manage_exercises")

