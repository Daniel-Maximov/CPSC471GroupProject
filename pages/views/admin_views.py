from urllib.parse import urlencode

from django.contrib.auth.hashers import make_password
from django.db import IntegrityError, connection, transaction
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils import timezone

from pages.forms import MOVEMENT_CATEGORIES, CreateAdminForm, CreateExerciseForm, EditExerciseForm
from src.queries.accounts import (
    check_admin_is_active,
    get_account_summary,
    get_admin_id,
    insert_account,
    insert_admin,
)
from src.queries.exercises import (
    exercise_in_use,
    get_all_exercises,
    get_exercise,
    insert_exercise,
    update_exercise,
)

# ---------------------------------------------------------------------------
# Admin accounts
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
# Exercise catalogue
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