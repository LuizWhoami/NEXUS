from decimal import Decimal
from rest_framework import generics, status, viewsets
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from apps.analytics.calculators.commercial import compute_commercial_intelligence
from apps.analytics.calculators.customers import compute_customer_intelligence
from apps.analytics.calculators.engine import (
    build_executive_overview,
    evaluate_performance_goals,
    resolve_date_range,
)
from apps.analytics.calculators.financial import (
    compute_financial_intelligence,
    simulate_financial_scenario,
)
from apps.analytics.calculators.registry import ensure_metric_definitions
from apps.analytics.models import (
    CustomerCycleConfig,
    MetricDefinition,
    MetricSnapshot,
    PerformanceGoal,
)
from apps.analytics.serializers import (
    CustomerCycleConfigSerializer,
    MetricDefinitionSerializer,
    MetricSnapshotSerializer,
    PerformanceGoalSerializer,
    ScenarioSimulationSerializer,
)
from apps.business.models import Category
from apps.core.permissions import HasOrganizationPermission, IsOrganizationMember


class MetricCatalogListView(generics.ListAPIView):
    serializer_class = MetricDefinitionSerializer
    permission_classes = [IsAuthenticated, IsOrganizationMember, HasOrganizationPermission]
    required_org_permission = "analytics.read"

    def get_queryset(self):
        ensure_metric_definitions()
        qs = MetricDefinition.objects.filter(is_active=True).order_by("domain", "name")
        domain = self.request.query_params.get("domain")
        if domain:
            qs = qs.filter(domain=domain.upper())
        return qs


class MetricSnapshotListView(generics.ListAPIView):
    serializer_class = MetricSnapshotSerializer
    permission_classes = [IsAuthenticated, IsOrganizationMember, HasOrganizationPermission]
    required_org_permission = "analytics.read"

    def get_queryset(self):
        return (
            MetricSnapshot.objects.select_related("metric")
            .filter(organization=self.request.tenant_org)
            .order_by("-period_end", "metric__code")
        )


class ExecutiveOverviewView(APIView):
    permission_classes = [IsAuthenticated, IsOrganizationMember, HasOrganizationPermission]
    required_org_permission = "analytics.read"

    def get(self, request):
        start_date, end_date = resolve_date_range(
            request.query_params.get("start_date"),
            request.query_params.get("end_date"),
            default_days=30,
        )
        category_id = request.query_params.get("category_id") or None
        persist = request.query_params.get("persist", "").lower() in ("true", "1")

        data = build_executive_overview(
            organization_id=request.tenant_org.id,
            start_date=start_date,
            end_date=end_date,
            category_id=category_id,
            persist_snapshots=persist,
        )
        categories = list(
            Category.objects.filter(organization=request.tenant_org)
            .values("id", "name", "category_type")
            .order_by("name")
        )
        for c in categories:
            c["id"] = str(c["id"])

        data["available_categories"] = categories
        data["currency"] = request.tenant_org.currency
        return Response(data)


class FinancialIntelligenceView(APIView):
    permission_classes = [IsAuthenticated, IsOrganizationMember, HasOrganizationPermission]
    required_org_permission = "analytics.read"

    def get(self, request):
        start_date, end_date = resolve_date_range(
            request.query_params.get("start_date"),
            request.query_params.get("end_date"),
            default_days=90,
        )
        category_id = request.query_params.get("category_id") or None
        payload = compute_financial_intelligence(
            organization_id=request.tenant_org.id,
            start_date=start_date,
            end_date=end_date,
            category_id=category_id,
        )
        payload["currency"] = request.tenant_org.currency
        return Response(payload)


class FinancialScenarioView(APIView):
    permission_classes = [IsAuthenticated, IsOrganizationMember, HasOrganizationPermission]
    required_org_permission = "analytics.read"

    def post(self, request):
        serializer = ScenarioSimulationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        vd = serializer.validated_data

        start_date, end_date = resolve_date_range(
            vd["start_date"].isoformat() if vd.get("start_date") else None,
            vd["end_date"].isoformat() if vd.get("end_date") else None,
            default_days=30,
        )
        fin = compute_financial_intelligence(
            organization_id=request.tenant_org.id,
            start_date=start_date,
            end_date=end_date,
        )
        sim = simulate_financial_scenario(
            base_net_revenue=Decimal(str(fin["accrual"]["net_revenue"])),
            base_expenses=Decimal(str(fin["accrual"]["expenses"])),
            revenue_delta_pct=vd["revenue_delta_pct"],
            expense_delta_pct=vd["expense_delta_pct"],
        )
        sim["period"] = fin["period"]
        return Response(sim)


class CustomerIntelligenceView(APIView):
    permission_classes = [IsAuthenticated, IsOrganizationMember, HasOrganizationPermission]
    required_org_permission = "analytics.read"

    def get(self, request):
        start_date, end_date = resolve_date_range(
            request.query_params.get("start_date"),
            request.query_params.get("end_date"),
            default_days=90,
        )
        segment_name = request.query_params.get("segment_name", "Padrão")
        payload = compute_customer_intelligence(
            organization_id=request.tenant_org.id,
            start_date=start_date,
            end_date=end_date,
            segment_name=segment_name,
        )
        payload["currency"] = request.tenant_org.currency
        return Response(payload)


class CustomerCycleConfigViewSet(viewsets.ModelViewSet):
    serializer_class = CustomerCycleConfigSerializer
    permission_classes = [IsAuthenticated, IsOrganizationMember, HasOrganizationPermission]
    required_org_permission = "analytics.read"

    def get_queryset(self):
        return CustomerCycleConfig.objects.filter(organization=self.request.tenant_org).order_by(
            "segment_name"
        )

    def perform_create(self, serializer):
        serializer.save(organization=self.request.tenant_org)


class PerformanceIntelligenceView(APIView):
    permission_classes = [IsAuthenticated, IsOrganizationMember, HasOrganizationPermission]
    required_org_permission = "analytics.read"

    def get(self, request):
        start_date, end_date = resolve_date_range(
            request.query_params.get("start_date"),
            request.query_params.get("end_date"),
            default_days=90,
        )
        category_id = request.query_params.get("category_id") or None
        commercial = compute_commercial_intelligence(
            organization_id=request.tenant_org.id,
            start_date=start_date,
            end_date=end_date,
            category_id=category_id,
        )
        goals_progress = evaluate_performance_goals(
            organization_id=request.tenant_org.id,
            start_date=start_date,
            end_date=end_date,
        )
        commercial["goals"] = goals_progress
        commercial["currency"] = request.tenant_org.currency
        return Response(commercial)


class PerformanceGoalViewSet(viewsets.ModelViewSet):
    serializer_class = PerformanceGoalSerializer
    permission_classes = [IsAuthenticated, IsOrganizationMember, HasOrganizationPermission]
    required_org_permission = "analytics.read"

    def get_queryset(self):
        return (
            PerformanceGoal.objects.select_related("category")
            .filter(organization=self.request.tenant_org)
            .order_by("-period_end", "name")
        )

    def perform_create(self, serializer):
        serializer.save(organization=self.request.tenant_org)

    def perform_destroy(self, instance):
        instance.soft_delete()
