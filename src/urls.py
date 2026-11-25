from django.contrib import admin
from django.urls import path, include
from pages import views
from pages import exercise_views

urlpatterns = [
    path("admin/", admin.site.urls),
    path("accounts/", include("authentication.urls")),
    path("", views.home, name="home"),
    path("admin-home/", views.admin_home, name="admin_home"),
    path("add-admin/", views.add_admin, name="add_admin"),
    path("personal-records/", views.personal_records, name="personal_records"),

    # Exercise catalogue
    path("exercises/", exercise_views.exercise_catalogue, name="exercise_catalogue"),

    # Admin exercise management
    path("exercises/manage/", exercise_views.manage_exercises, name="manage_exercises"),
    path("exercises/add/", exercise_views.add_exercise, name="add_exercise"),
    path("exercises/edit/<int:exercise_id>/", exercise_views.edit_exercise, name="edit_exercise"),
    path("exercises/toggle/<int:exercise_id>/", exercise_views.toggle_exercise, name="toggle_exercise"),
]