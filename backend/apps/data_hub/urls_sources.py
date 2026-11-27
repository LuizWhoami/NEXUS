from django.urls import include, path
from rest_framework.routers import DefaultRouter
from apps.data_hub.views import DataSourceViewSet

router = DefaultRouter()
router.register(r"", DataSourceViewSet, basename="data-sources")

urlpatterns = [
    path("", include(router.urls)),
]
