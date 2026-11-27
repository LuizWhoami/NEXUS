from django.urls import path
from apps.analytics.views import FinancialIntelligenceView, FinancialScenarioView

urlpatterns = [
    path("summary/", FinancialIntelligenceView.as_view(), name="financial-summary"),
    path("simulate/", FinancialScenarioView.as_view(), name="financial-simulate"),
]
