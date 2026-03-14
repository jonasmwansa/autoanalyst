"""users/auth_urls.py — public schema auth endpoints"""

from django.urls import path
from rest_framework_simplejwt.views import TokenRefreshView, TokenVerifyView
from .views import CustomTokenObtainPairView, AcceptInvitationView

app_name = "auth"

urlpatterns = [
    path("login/", CustomTokenObtainPairView.as_view(), name="login"),
    path("token/refresh/", TokenRefreshView.as_view(), name="token-refresh"),
    path("token/verify/", TokenVerifyView.as_view(), name="token-verify"),
    path("accept-invitation/", AcceptInvitationView.as_view(), name="accept-invitation"),
]
