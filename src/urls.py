from django.contrib import admin
from django.urls import path, include
from pages import views
from pages import constraint_views          # NEW

urlpatterns = [
    path('admin/', admin.site.urls),
    path("accounts/", include("authentication.urls")),
    path("", views.home, name="home"),
    path("admin-home/", views.admin_home, name="admin_home"),
    path("add-admin/", views.add_admin, name="add_admin"),
    path("personal-records/", views.personal_records, name="personal_records"),
    path("workout-session/", views.workout_session, name="workout_session"),
    path("workout-session/submit/", views.submit_workout_session, name="submit_workout_session"),
    path("constraints/", constraint_views.health_constraints, name="health_constraints"),                       # NEW
    path("constraints/add/", constraint_views.add_health_constraint, name="add_health_constraint"),             # NEW
    path("constraints/<int:constraint_id>/resolve/", constraint_views.resolve_constraint,
         name="resolve_health_constraint"),                                                                     # NEW
]