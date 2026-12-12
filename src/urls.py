from django.contrib import admin
from django.urls import path, include
from pages import views

urlpatterns = [
    path('admin/', admin.site.urls),
    path("accounts/", include("authentication.urls")),
    path("", views.home, name="home"),
    path("admin-home/", views.admin_home, name="admin_home"),
    path("add-admin/", views.add_admin, name="add_admin"),
    path("personal-records/", views.personal_records, name="personal_records"),
    path("workout-session/", views.workout_session, name="workout_session"),
    path("workout-session/submit/", views.submit_workout_session, name="submit_workout_session"),
    path("goals/", views.goals, name="goals"),
    path("exercises/create/", views.create_exercise, name="create_exercise"),
    path("exercises/edit/", views.edit_exercise, name="edit_exercise"),
]
