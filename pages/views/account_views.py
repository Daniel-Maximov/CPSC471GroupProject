from django.contrib.auth.hashers import check_password, make_password
from django.db import connection, transaction
from django.shortcuts import redirect, render

from pages.forms import CreateAccountForm, LoginForm
from src.queries.accounts import get_account_type, get_login_account, insert_account


def create_account(request):
    form = CreateAccountForm(request.POST if request.method == "POST" else None)
    if request.method == "POST" and form.is_valid():
        data = form.cleaned_data
        with transaction.atomic(), connection.cursor() as cursor:
            account_id = insert_account(
                cursor,
                data["username"],
                data["first_name"],
                data["middle_name"] or None,
                data["last_name"],
                data["email"],
                make_password(data["password"]),
            )

        request.session.cycle_key()
        request.session["AccountId"] = account_id
        return redirect("member_setup")

    return render(request, "accountlogin/create_account.html", {"form": form})


def login_account(request):
    if request.method == "POST":
        form = LoginForm(request.POST)
        if form.is_valid():
            account = get_login_account(form.cleaned_data["username"])

            if account and account[2] and check_password(form.cleaned_data["password"], account[1]):
                request.session.cycle_key()
                request.session["AccountId"] = account[0]

                account_type = get_account_type(account[0])
                if account_type:
                    is_admin, is_member = account_type
                    if is_member:
                        return redirect("home")
                    if is_admin:
                        return redirect("admin_home")
                    return redirect("member_setup")

            form.add_error(None, "Incorrect username or password.")
    else:
        form = LoginForm()

    return render(request, "authentication/login.html", {"form": form})


def logout_account(request):
    if request.method == "POST":
        request.session.flush()
    return redirect("login")