"""users/urls.py — tenant-scoped user management"""

from django.urls import path
from . import views

app_name = "users"

urlpatterns = [
    # Profile
    path("me/", views.MeView.as_view(), name="me"),
    path("me/change-password/", views.ChangePasswordView.as_view(), name="change-password"),

    # Team
    path("", views.UserListView.as_view(), name="list"),
    path("<uuid:id>/", views.UserDetailView.as_view(), name="detail"),

    # Invitations
    path("invite/", views.InviteUserView.as_view(), name="invite"),
    path("invitations/", views.InvitationListView.as_view(), name="invitations"),
]
