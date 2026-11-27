from django.urls import include, path
from rest_framework.routers import DefaultRouter
from apps.data_hub.views import ImportJobViewSet

router = DefaultRouter()
router.register(r"", ImportJobViewSet, basename="import-jobs")

urlpatterns = [
    path("", include(router.urls)),
]
