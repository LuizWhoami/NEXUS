from datetime import date, timedelta
from decimal import Decimal
from typing import Any
from django.utils import timezone
from apps.analytics.calculators.commercial import compute_commercial_intelligence
from apps.analytics.calculators.customers import compute_customer_intelligence
from apps.analytics.calculators.financial import compute_financial_intelligence
from apps.analytics.calculators.registry import ensure_metric_definitions
from apps.analytics.models import MetricSnapshot, PerformanceGoal


def resolve_date_range(
    start_str: str | None = None,
    end_str: str | None = None,
    default_days: int = 30,
) -> tuple[date, date]:
    today = timezone.localdate()
    end_date = date.fromisoformat(end_str) if end_str else today
    start_date = date.fromisoformat(start_str) if start_str else (end_date - timedelta(days=default_days - 1))
    if start_date > end_date:
        start_date, end_date = end_date, start_date
    return start_date, end_date


def build_executive_overview(
    *,
    organization_id,
    start_date: date,
    end_date: date,
    category_id: str | None = None,
    persist_snapshots: bool = False,
) -> dict[str, Any]:
    """
    Orquestra os motores financeiro, comercial e de clientes e, opcionalmente,
    persiste snapshots auditáveis em MetricSnapshot.
    """
    fin = compute_financial_intelligence(
        organization_id=organization_id,
        start_date=start_date,
        end_date=end_date,
        category_id=category_id,
    )
    com = compute_commercial_intelligence(
        organization_id=organization_id,
        start_date=start_date,
        end_date=end_date,
        category_id=category_id,
    )
    cust = compute_customer_intelligence(
        organization_id=organization_id,
        start_date=start_date,
        end_date=end_date,
    )

    if persist_snapshots and not category_id:
        definitions = ensure_metric_definitions()
        snapshot_values: dict[str, tuple[float | None, bool, str]] = {
            "gross_revenue": (fin["accrual"]["gross_revenue"], True, ""),
            "net_revenue": (fin["accrual"]["net_revenue"], True, ""),
            "expenses": (fin["accrual"]["expenses"], True, ""),
            "operating_result": (fin["accrual"]["operating_result"], True, ""),
            "operating_margin": (fin["accrual"]["operating_margin_pct"], True, ""),
            "net_margin": (fin["accrual"]["net_margin_pct"], True, ""),
            "cash_flow": (fin["cash"]["net_cash_flow"], True, ""),
            "accounts_receivable": (fin["cash"]["accounts_receivable"], True, ""),
            "accounts_payable": (fin["cash"]["accounts_payable"], True, ""),
            "estimated_break_even": (fin["accrual"]["estimated_break_even"], True, ""),
            "total_sales_amount": (com["kpis"]["total_sales_amount"], True, ""),
            "sales_volume": (float(com["kpis"]["sales_volume"]), True, ""),
            "average_ticket": (com["kpis"]["average_ticket"], True, ""),
            "commercial_growth": (com["kpis"]["commercial_growth_pct"], True, ""),
            "conversion_rate": (
                com["kpis"]["conversion_rate_pct"],
                com["kpis"]["conversion_rate_pct"] is not None,
                com["kpis"]["conversion_note"],
            ),
            "active_customers": (float(cust["kpis"]["active_customers"]), True, ""),
            "new_customers": (float(cust["kpis"]["new_customers"]), True, ""),
            "recurring_customers": (float(cust["kpis"]["recurring_customers"]), True, ""),
            "retention_rate": (cust["kpis"]["retention_rate_pct"], True, ""),
            "estimated_churn_rate": (cust["kpis"]["estimated_churn_rate_pct"], True, ""),
            "estimated_ltv": (
                cust["kpis"]["estimated_ltv"],
                cust["kpis"]["ltv_is_reliable"],
                cust["kpis"]["ltv_note"],
            ),
        }

        for code, (val, reliable, note) in snapshot_values.items():
            metric_def = definitions.get(code)
            if not metric_def:
                continue
            MetricSnapshot.unscoped.update_or_create(
                organization_id=organization_id,
                metric=metric_def,
                period_start=start_date,
                period_end=end_date,
                dimension_key="",
                dimension_value="",
                deleted_at__isnull=True,
                defaults={
                    "value": Decimal(str(val)) if val is not None else None,
                    "is_reliable": reliable,
                    "reliability_note": note[:255],
                },
            )

    return {
        "period": {
            "start_date": start_date.isoformat(),
            "end_date": end_date.isoformat(),
        },
        "financial": fin,
        "commercial": com,
        "customers": cust,
    }


def evaluate_performance_goals(
    *,
    organization_id,
    start_date: date,
    end_date: date,
) -> list[dict[str, Any]]:
    goals = PerformanceGoal.unscoped.filter(
        organization_id=organization_id,
        deleted_at__isnull=True,
        period_end__gte=start_date,
        period_start__lte=end_date,
    ).select_related("category")

    results: list[dict[str, Any]] = []
    for goal in goals:
        cat_id = str(goal.category_id) if goal.category_id else None
        overview = build_executive_overview(
            organization_id=organization_id,
            start_date=goal.period_start,
            end_date=goal.period_end,
            category_id=cat_id,
            persist_snapshots=False,
        )
        mapping = {
            "gross_revenue": overview["financial"]["accrual"]["gross_revenue"],
            "net_revenue": overview["financial"]["accrual"]["net_revenue"],
            "operating_result": overview["financial"]["accrual"]["operating_result"],
            "sales_volume": overview["commercial"]["kpis"]["sales_volume"],
            "average_ticket": overview["commercial"]["kpis"]["average_ticket"],
            "active_customers": overview["customers"]["kpis"]["active_customers"],
        }
        actual_raw = mapping.get(goal.metric_code)
        actual_val = Decimal(str(actual_raw)) if actual_raw is not None else Decimal("0.00")
        attainment_pct = (
            float(((actual_val / goal.target_value) * Decimal("100")).quantize(Decimal("0.01")))
            if goal.target_value > Decimal("0.00")
            else 0.0
        )
        results.append(
            {
                "id": str(goal.id),
                "name": goal.name,
                "metric_code": goal.metric_code,
                "category_name": goal.category.name if goal.category else None,
                "period_start": goal.period_start.isoformat(),
                "period_end": goal.period_end.isoformat(),
                "target_value": float(goal.target_value),
                "actual_value": float(actual_val),
                "attainment_pct": attainment_pct,
                "status": "ACHIEVED" if attainment_pct >= 100.0 else "IN_PROGRESS",
            }
        )
    return results
