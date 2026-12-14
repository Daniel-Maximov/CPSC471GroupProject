from django.contrib import admin
from django.urls import path
from pages import views

urlpatterns = [
    path('admin/', admin.site.urls),
    path("accounts/login/", views.login_account, name="login"),
    path("accounts/create-account/", views.create_account, name="create_account"),
    path("accounts/member-setup/", views.member_setup, name="member_setup"),
    path("accounts/logout/", views.logout_account, name="logout"),
    path("accounts/deactivate/", views.deactivate_account, name="deactivate_account"),
    path("", views.home, name="home"),
    path("admin-home/", views.admin_home, name="admin_home"),
    path("add-admin/", views.add_admin, name="add_admin"),
    path("personal-records/", views.personal_records, name="personal_records"),
    path("workout-session/", views.workout_session, name="workout_session"),
    path("workout-session/submit/", views.submit_workout_session, name="submit_workout_session"),
    path("goals/", views.goals, name="goals"),
    path("exercises/create/", views.create_exercise, name="create_exercise"),
    path("exercises/edit/", views.edit_exercise, name="edit_exercise"),
    path("goals/submit/", views.create_goal, name="create_goal"),
    path("health-constraints/", views.health_constraints, name="health_constraints"),
    path("health-constraints/submit/", views.submit_health_constraint, name="submit_health_constraint"),
    path("health-constraints/<int:constraint_id>/resolve/", views.resolve_health_constraint,
         name="resolve_health_constraint"),
    path("workout-history/", views.workout_history, name="workout_history"),
]
