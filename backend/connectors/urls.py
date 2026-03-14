"""connectors/urls.py"""

from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import DataSourceViewSet

app_name = "connectors"

router = DefaultRouter()
router.register("", DataSourceViewSet, basename="datasource")

urlpatterns = [
    path("", include(router.urls)),
]
