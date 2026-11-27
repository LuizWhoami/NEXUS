from django.contrib import admin
from apps.analytics.models import (
    CustomerCycleConfig,
    MetricDefinition,
    MetricSnapshot,
    PerformanceGoal,
)


@admin.register(MetricDefinition)
class MetricDefinitionAdmin(admin.ModelAdmin):
    list_display = ("code", "name", "domain", "unit", "default_periodicity", "is_active")
    list_filter = ("domain", "is_active")
    search_fields = ("code", "name")


@admin.register(MetricSnapshot)
class MetricSnapshotAdmin(admin.ModelAdmin):
    list_display = ("metric", "organization", "period_start", "period_end", "value", "is_reliable")
    list_filter = ("metric__domain", "is_reliable")


@admin.register(CustomerCycleConfig)
class CustomerCycleConfigAdmin(admin.ModelAdmin):
    list_display = (
        "organization",
        "segment_name",
        "expected_repurchase_days",
        "at_risk_days",
        "inactive_days",
    )


@admin.register(PerformanceGoal)
class PerformanceGoalAdmin(admin.ModelAdmin):
    list_display = ("name", "metric_code", "period_start", "period_end", "target_value", "organization")
