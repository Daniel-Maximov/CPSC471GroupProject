from django.db import connection, transaction
from django.shortcuts import redirect, render

from pages.forms import CreateMemberForm
from src.queries.accounts import get_account_summary, get_member, insert_member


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