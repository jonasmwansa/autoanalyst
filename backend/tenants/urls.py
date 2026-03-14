"""tenants/urls.py"""

from django.urls import path
from . import views

app_name = "tenants"

urlpatterns = [
    path("register/", views.TenantRegistrationView.as_view(), name="register"),
    path("me/", views.TenantDetailView.as_view(), name="detail"),
    path("settings/", views.TenantSettingsView.as_view(), name="settings"),
]
