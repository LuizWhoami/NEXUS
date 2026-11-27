from django.urls import path
from apps.analytics.views import (
    ExecutiveOverviewView,
    MetricCatalogListView,
    MetricSnapshotListView,
)

urlpatterns = [
    path("metrics/", MetricCatalogListView.as_view(), name="analytics-metrics"),
    path("snapshots/", MetricSnapshotListView.as_view(), name="analytics-snapshots"),
    path("overview/", ExecutiveOverviewView.as_view(), name="analytics-overview"),
]
