"""
Banking Application — URL Configuration
==========================================
"""

from django.urls import path
from . import views

app_name = "banking"

urlpatterns = [
    # Authentication
    path("", views.login_view, name="login"),
    path("login/", views.login_view, name="login_alias"),
    path("logout/", views.logout_view, name="logout"),

    # Dashboard router
    path("dashboard/", views.dashboard, name="dashboard"),

    # Client
    path("dashboard/client/", views.dashboard_client, name="dashboard_client"),
    path("virement/", views.faire_virement, name="virement"),

    # Employee
    path("operation/", views.faire_operation, name="operation"),

    # Staff / Admin
    path("dashboard/staff/", views.dashboard_staff, name="dashboard_staff"),
    path("create-client/", views.create_client, name="create_client"),
]
