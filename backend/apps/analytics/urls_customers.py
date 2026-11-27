from django.urls import include, path
from rest_framework.routers import DefaultRouter
from apps.analytics.views import CustomerCycleConfigViewSet, CustomerIntelligenceView

router = DefaultRouter()
router.register(r"cycle-configs", CustomerCycleConfigViewSet, basename="customer-cycle-configs")

urlpatterns = [
    path("summary/", CustomerIntelligenceView.as_view(), name="customers-summary"),
    path("", include(router.urls)),
]
