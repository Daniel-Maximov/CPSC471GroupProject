from django.shortcuts import redirect, render

from pages.forms import PRForm
from pages.helper import display_pr
from src.queries.accounts import check_member_is_active, get_member
from src.queries.personal_records import get_personal_records


def personal_records(request):
    account_id = request.session.get("AccountId")
    if account_id is None or not check_member_is_active(account_id):
        return redirect("login")

    member = get_member(account_id)
    if member is None:
        return redirect("login")

    form = PRForm(request.GET or None)
    chart_data = None

    if request.GET and form.is_valid():
        exercise_id = form.cleaned_data["exercise_id"]
        pr_type = form.cleaned_data["pr_type"]

        pr_records = get_personal_records(member[0], exercise_id, pr_type)
        chart_data = display_pr(pr_records, member[1], pr_type)

    return render(request, "pages/personrecord/pr.html", {
        "chart_data": chart_data,
        "form": form,
    })