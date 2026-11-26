from django.urls import path
from . import views

urlpatterns = [
    path("login/", views.login_account, name="login"),
    path("create-account/", views.create_account, name="create_account"),
    path("member-setup/", views.member_setup, name="member_setup"),
    path("logout/", views.logout_account, name="logout"),
]