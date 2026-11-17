from django.contrib import messages
from django.shortcuts import redirect, render
from .forms import CreateAccountForm, LoginForm
from django.contrib.auth.hashers import make_password, check_password
from django.contrib.auth import authenticate, login as auth_login
from django.db import connection

def create_account(request):

    if request.method == "POST":
        form = CreateAccountForm(request.POST)
        if form.is_valid():

            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    INSERT INTO ACCOUNT (Username, Firstname, Middlename, Lastname, Email, Passwordhash)
                    VALUES (%s, %s, %s, %s, %s, %s)
                    """,
            (
                        form.cleaned_data["username"],
                        form.cleaned_data["first_name"],
                        form.cleaned_data["middle_name"] or None,
                        form.cleaned_data["last_name"],
                        form.cleaned_data["email"],
                        make_password(form.cleaned_data["password"]),
                    ),
                )

            messages.success(request, "Your account has been created. You can now log in.")
            return redirect("login")
    else:
        form = CreateAccountForm()

    return render(request, "accountlogin/create_account.html", {"form": form})

def login_account(request):

    if request.method == "POST":
        form = LoginForm(request.POST)
        if form.is_valid():
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT AccountId, Passwordhash, IsActive
                    FROM ACCOUNT
                    WHERE Username = %s
                    """,
                    [form.cleaned_data["username"]],
                )
                account = cursor.fetchone()

            if account and account[2] and check_password(form.cleaned_data["password"], account[1]):

                request.session.cycle_key()
                request.session["AccountId"] = account[0]
                return redirect("home")

            form.add_error(None, "Incorrect username or password.")
    else:
        form = LoginForm()

    return render(request, "authentication/login.html", {"form": form})


def logout_account(request):
    if request.method == "POST":
        request.session.flush()
    return redirect("login")
