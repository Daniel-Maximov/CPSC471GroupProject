from django.shortcuts import redirect, render

from src.queries.accounts import get_account_summary, get_account_type


def home(request):
    return _render_home(request)


def admin_home(request):
    return _render_home(request, require_admin=True)


def _render_home(request, require_admin=False):
    account_id = request.session.get("AccountId")
    if account_id is None:
        return redirect("login")

    summary = get_account_summary(account_id)
    if summary is None or not summary[0]:
        request.session.flush()
        return redirect("login")

    is_admin, is_member = get_account_type(account_id)

    if not is_admin and not is_member:
        return redirect("member_setup")
    if require_admin and not is_admin:
        return redirect("home")

    if is_admin and is_member:
        template = "pages/admin_member_home.html"
    elif is_admin:
        template = "pages/admin_home.html"
    else:
        template = "pages/member_home.html"

    return render(request, template, {"account_username": summary[1]})