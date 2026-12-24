from django.urls import path
from django.contrib.auth import views as auth_views

from . import views
from .forms import EmailLoginForm


app_name = "accounts"

urlpatterns = [
    path(
        "login/",
        auth_views.LoginView.as_view(
            template_name="accounts/login.html",
            authentication_form=EmailLoginForm
        ),
        name="login"
    ),
    path(
        "logout/",
        auth_views.LogoutView.as_view(),
        name="logout"
    ),
    path(
        "dashboard/",
        views.dashboard,
        name="dashboard"
    ),
    path(
        "organization/<uuid:organization_id>/",
        views.organization_dashboard,
        name="organization_dashboard"
    ),
    path(
        "invitations/accept/<str:raw_token>/",
        views.invitation_accept,
        name="invitation_accept"
    ),
]
