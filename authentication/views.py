from django.contrib.auth.hashers import check_password, make_password
from django.db import connection, transaction
from django.shortcuts import redirect, render

from src.queries.accounts import (
    get_account_summary,
    get_account_type,
    get_login_account,
    get_member,
    insert_account,
    insert_member,
)
from .forms import CreateAccountForm, CreateMemberForm, LoginForm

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
            account = get_login_account(form.cleaned_data["username"])   # (AccountId, Passwordhash, IsActive)

            if account and account[2] and check_password(form.cleaned_data["password"], account[1]):
                request.session.cycle_key()
                request.session["AccountId"] = account[0]

                account_type = get_account_type(account[0])              # (is_admin, is_member)
                if account_type:
                    is_admin, is_member = account_type
                    if is_member:
                        return redirect("home")          # member, or admin + member
                    if is_admin:
                        return redirect("admin_home")    # admin only
                    return redirect("member_setup")      # neither yet

            form.add_error(None, "Incorrect username or password.")
    else:
        form = LoginForm()

    return render(request, "authentication/login.html", {"form": form})


def member_setup(request):
    account_id = request.session.get("AccountId")
    if account_id is None:
        return redirect("login")

    account = get_account_summary(account_id)                            # (is_active, username, is_admin)
    if account is None or not account[0]:
        request.session.flush()
        return redirect("login")
    if get_member(account_id) is not None:                               # already a member
        return redirect("home")

    form = CreateMemberForm(request.POST if request.method == "POST" else None)
    if request.method == "POST" and form.is_valid():
        data = form.cleaned_data
        with transaction.atomic(), connection.cursor() as cursor:
            insert_member(
                cursor,
                account_id,
                data["date_of_birth"],
                data["sex"],
                data["height"],
                data["training_experience_level"],
                data["preferred_units"],
            )
        return redirect("home")

    return render(request, "accountlogin/member_setup.html", {"form": form})

def logout_account(request):
    if request.method == "POST":
        request.session.flush()
    return redirect("login")
