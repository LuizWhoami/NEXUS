from rest_framework import serializers
from apps.analytics.models import (
    CustomerCycleConfig,
    MetricDefinition,
    MetricSnapshot,
    PerformanceGoal,
)


class MetricDefinitionSerializer(serializers.ModelSerializer):
    class Meta:
        model = MetricDefinition
        fields = (
            "id",
            "code",
            "name",
            "domain",
            "description",
            "formula",
            "unit",
            "default_periodicity",
            "data_source_domain",
            "calculation_rules",
            "limitations",
            "updated_at",
        )
        read_only_fields = fields


class MetricSnapshotSerializer(serializers.ModelSerializer):
    metric_code = serializers.CharField(source="metric.code", read_only=True)
    metric_name = serializers.CharField(source="metric.name", read_only=True)
    unit = serializers.CharField(source="metric.unit", read_only=True)

    class Meta:
        model = MetricSnapshot
        fields = (
            "id",
            "metric_code",
            "metric_name",
            "unit",
            "period_start",
            "period_end",
            "value",
            "is_reliable",
            "reliability_note",
            "updated_at",
        )
        read_only_fields = fields


class CustomerCycleConfigSerializer(serializers.ModelSerializer):
    class Meta:
        model = CustomerCycleConfig
        fields = (
            "id",
            "segment_name",
            "expected_repurchase_days",
            "at_risk_days",
            "inactive_days",
            "min_history_days_for_ltv",
            "updated_at",
        )
        read_only_fields = ("id", "updated_at")

    def validate(self, attrs):
        expected = attrs.get("expected_repurchase_days", getattr(self.instance, "expected_repurchase_days", 30))
        at_risk = attrs.get("at_risk_days", getattr(self.instance, "at_risk_days", 60))
        inactive = attrs.get("inactive_days", getattr(self.instance, "inactive_days", 120))
        if not (expected <= at_risk <= inactive):
            raise serializers.ValidationError(
                "As janelas devem obedecer: expected_repurchase_days <= at_risk_days <= inactive_days."
            )
        return attrs


class PerformanceGoalSerializer(serializers.ModelSerializer):
    category_name = serializers.CharField(source="category.name", read_only=True, default=None)

    class Meta:
        model = PerformanceGoal
        fields = (
            "id",
            "name",
            "metric_code",
            "category",
            "category_name",
            "period_start",
            "period_end",
            "target_value",
            "notes",
            "created_at",
        )
        read_only_fields = ("id", "category_name", "created_at")


class ScenarioSimulationSerializer(serializers.Serializer):
    start_date = serializers.DateField(required=False)
    end_date = serializers.DateField(required=False)
    revenue_delta_pct = serializers.DecimalField(max_digits=7, decimal_places=2, default="0.00")
    expense_delta_pct = serializers.DecimalField(max_digits=7, decimal_places=2, default="0.00")
