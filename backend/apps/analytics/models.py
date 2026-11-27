from decimal import Decimal
from django.db import models
from apps.core.models import TenantAwareModel, TimestampedModel


class MetricDefinition(TimestampedModel):
    """
    Catálogo formal e auditável de todas as métricas suportadas pelo NEXUS Analytics Engine.
    """

    class Domain(models.TextChoices):
        FINANCIAL = "FINANCIAL", "Financeiro"
        COMMERCIAL = "COMMERCIAL", "Comercial"
        CUSTOMER = "CUSTOMER", "Clientes"
        PERFORMANCE = "PERFORMANCE", "Desempenho"

    class Periodicity(models.TextChoices):
        DAILY = "DAILY", "Diária"
        MONTHLY = "MONTHLY", "Mensal"
        QUARTERLY = "QUARTERLY", "Trimestral"
        CUSTOM = "CUSTOM", "Período Customizado"

    code = models.CharField(max_length=80, unique=True, db_index=True)
    name = models.CharField(max_length=150)
    domain = models.CharField(max_length=25, choices=Domain.choices, db_index=True)
    description = models.TextField()
    formula = models.TextField()
    unit = models.CharField(max_length=32)  # Ex.: "BRL", "%", "count", "days", "ratio"
    default_periodicity = models.CharField(
        max_length=20,
        choices=Periodicity.choices,
        default=Periodicity.MONTHLY,
    )
    data_source_domain = models.CharField(max_length=64)
    calculation_rules = models.JSONField(default=dict)
    limitations = models.TextField(blank=True, default="")
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["domain", "name"]

    def __str__(self):
        return f"{self.name} ({self.code})"


class MetricSnapshot(TenantAwareModel):
    """
    Armazena resultados calculados e versionados de métricas para um período e organização.
    """

    metric = models.ForeignKey(
        MetricDefinition,
        on_delete=models.CASCADE,
        related_name="snapshots",
    )
    period_start = models.DateField(db_index=True)
    period_end = models.DateField(db_index=True)
    granularity = models.CharField(max_length=20, default="CUSTOM")
    dimension_key = models.CharField(max_length=80, blank=True, default="")
    dimension_value = models.CharField(max_length=150, blank=True, default="")

    value = models.DecimalField(max_digits=18, decimal_places=4, null=True, blank=True)
    previous_value = models.DecimalField(max_digits=18, decimal_places=4, null=True, blank=True)
    variation_pct = models.DecimalField(max_digits=10, decimal_places=4, null=True, blank=True)

    is_reliable = models.BooleanField(default=True)
    reliability_note = models.CharField(max_length=255, blank=True, default="")
    metadata = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ["-period_end", "metric__code"]
        indexes = [
            models.Index(fields=["organization", "metric", "period_start", "period_end"]),
            models.Index(fields=["organization", "period_end"]),
        ]

    def __str__(self):
        return f"{self.metric.code} [{self.period_start}..{self.period_end}] = {self.value}"


class CustomerCycleConfig(TenantAwareModel):
    """
    Permite configurar janelas de observação comercial por organização/segmento
    para evitar classificar clientes como perdidos por janelas arbitrárias.
    """

    segment_name = models.CharField(max_length=80, default="Padrão")
    expected_repurchase_days = models.PositiveIntegerField(default=30)
    at_risk_days = models.PositiveIntegerField(default=60)
    inactive_days = models.PositiveIntegerField(default=120)
    min_history_days_for_ltv = models.PositiveIntegerField(default=90)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["organization", "segment_name"],
                condition=models.Q(deleted_at__isnull=True),
                name="uq_customer_cycle_org_segment",
            )
        ]

    def __str__(self):
        return f"Ciclo {self.segment_name} ({self.expected_repurchase_days}d / {self.inactive_days}d)"


class PerformanceGoal(TenantAwareModel):
    """
    Metas operacionais e comerciais da organização para acompanhamento de desempenho.
    """

    class TargetMetric(models.TextChoices):
        GROSS_REVENUE = "gross_revenue", "Receita Bruta (Competência)"
        NET_REVENUE = "net_revenue", "Receita Líquida"
        OPERATING_RESULT = "operating_result", "Resultado Operacional"
        SALES_VOLUME = "sales_volume", "Volume de Vendas"
        AVERAGE_TICKET = "average_ticket", "Ticket Médio"
        ACTIVE_CUSTOMERS = "active_customers", "Clientes Ativos"

    name = models.CharField(max_length=150)
    metric_code = models.CharField(max_length=64, choices=TargetMetric.choices)
    category = models.ForeignKey(
        "business.Category",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="goals",
    )
    period_start = models.DateField(db_index=True)
    period_end = models.DateField(db_index=True)
    target_value = models.DecimalField(max_digits=15, decimal_places=2)
    notes = models.CharField(max_length=255, blank=True, default="")

    class Meta:
        ordering = ["-period_end", "name"]
        indexes = [
            models.Index(fields=["organization", "period_start", "period_end"]),
        ]

    def __str__(self):
        return f"{self.name}: {self.target_value}"
