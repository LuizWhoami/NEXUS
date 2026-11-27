from django.urls import include, path
from rest_framework.routers import DefaultRouter
from apps.analytics.views import PerformanceGoalViewSet, PerformanceIntelligenceView

router = DefaultRouter()
router.register(r"goals", PerformanceGoalViewSet, basename="performance-goals")

urlpatterns = [
    path("summary/", PerformanceIntelligenceView.as_view(), name="performance-summary"),
    path("", include(router.urls)),
]
