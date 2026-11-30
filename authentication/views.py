from django.contrib.auth.hashers import make_password, check_password
from django.db import connection, transaction
from django.shortcuts import redirect, render
from .forms import CreateAccountForm, LoginForm, CreateMemberForm
from src import queries


def create_account(request):
    form = CreateAccountForm(request.POST if request.method == "POST" else None)
    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            with connection.cursor() as cursor:
                cursor.execute(
                    queries.create_account_query(),
                    [
                        form.cleaned_data["username"],
                        form.cleaned_data["first_name"],
                        form.cleaned_data["middle_name"] or None,
                        form.cleaned_data["last_name"],
                        form.cleaned_data["email"],
                        make_password(form.cleaned_data["password"]),
                    ],
                )
                account_id = cursor.lastrowid

        request.session.cycle_key()
        request.session["AccountId"] = account_id
        return redirect("member_setup")

    return render(request, "accountlogin/create_account.html", {"form": form})

def login_account(request):

    if request.method == "POST":
        form = LoginForm(request.POST)
        if form.is_valid():
            with connection.cursor() as cursor:
                cursor.execute(
                    queries.check_account_query(),
                    [form.cleaned_data["username"]],
                )
                account = cursor.fetchone()

            if account and account[2] and check_password(form.cleaned_data["password"], account[1]):
                request.session.cycle_key()
                request.session["AccountId"] = account[0]

                account_type = get_account_type(account[0])
                if account_type and account_type[0]: # if Admin
                    return redirect("admin_home")

                if account_type and account_type[1]: # if Member
                    return redirect("home")

                if account_type:
                    return redirect("member_setup")

            form.add_error(None, "Incorrect username or password.")
    else:
        form = LoginForm()

    return render(request, "authentication/login.html", {"form": form})


def member_setup(request):
    account_id = request.session.get("AccountId")
    if account_id is None:
        return redirect("login")

    with connection.cursor() as cursor:
        cursor.execute(
            """
                SELECT a.IsActive,
                       EXISTS (
                           SELECT 1 FROM MEMBER m
                           WHERE m.AccountId = a.AccountId
                       )
                FROM ACCOUNT a
                WHERE a.AccountId = %s
                """,
            [account_id],
        )
        account = cursor.fetchone()

    if account is None or not account[0]:
        request.session.flush()
        return redirect("login")
    if account[1]:
        return redirect("home")

    form = CreateMemberForm(request.POST if request.method == "POST" else None)
    if request.method == "POST" and form.is_valid():
        data = form.cleaned_data
        with transaction.atomic():
            with connection.cursor() as cursor:
                cursor.execute(
                    queries.create_member(),
                    [
                        account_id,
                        data["date_of_birth"],
                        data["sex"],
                        data["height"],
                        data["training_experience_level"],
                        data["preferred_units"],
                    ],
                )
        return redirect("home")

    return render(request, "accountlogin/member_setup.html", {"form": form})


def get_account_type(accountId):
    with connection.cursor() as cursor:
        cursor.execute(
            queries.get_account_type_query(),
            [accountId],
        )
        return cursor.fetchone()

def logout_account(request):
    if request.method == "POST":
        request.session.flush()
    return redirect("login")
