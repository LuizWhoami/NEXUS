from datetime import date, timedelta
from decimal import Decimal
from typing import Any
from django.db.models import Count, Max, Min, Sum
from apps.analytics.models import CustomerCycleConfig
from apps.business.models import Customer, SalesRecord


def _q2(val: Decimal | None) -> Decimal:
    return (val or Decimal("0.00")).quantize(Decimal("0.01"))


def _assign_rfm_segment(
    *,
    recency_days: int,
    frequency: int,
    monetary: Decimal,
    avg_monetary: Decimal,
    expected_days: int,
    at_risk_days: int,
    inactive_days: int,
) -> tuple[str, str]:
    """
    Classificação interpretável ancorada no ciclo comercial da organização:
    - Não marca cliente como inativo antes de ultrapassar `inactive_days`.
    """
    if recency_days > inactive_days:
        return "INACTIVE", "Clientes Inativos"
    if recency_days > at_risk_days:
        return "AT_RISK", "Clientes em Risco de Inatividade"
    if frequency >= 3 and monetary >= avg_monetary and recency_days <= expected_days:
        return "HIGH_VALUE", "Clientes de Alto Valor"
    if frequency >= 2 and recency_days <= at_risk_days:
        return "FREQUENT", "Clientes Frequentes"
    return "RECENT", "Clientes Recentes"


def compute_customer_intelligence(
    *,
    organization_id,
    start_date: date,
    end_date: date,
    segment_name: str = "Padrão",
) -> dict[str, Any]:
    cycle_cfg, _ = CustomerCycleConfig.unscoped.get_or_create(
        organization_id=organization_id,
        segment_name=segment_name,
        deleted_at__isnull=True,
        defaults={
            "expected_repurchase_days": 30,
            "at_risk_days": 60,
            "inactive_days": 120,
            "min_history_days_for_ltv": 90,
        },
    )

    span_days = max((end_date - start_date).days + 1, 1)
    prev_end = start_date - timedelta(days=1)
    prev_start = prev_end - timedelta(days=span_days - 1)

    completed_sales = SalesRecord.unscoped.filter(
        organization_id=organization_id,
        deleted_at__isnull=True,
        status=SalesRecord.Status.COMPLETED,
        customer__isnull=False,
    )

    # Histórico global da base de clientes identificados para RFM e guarda de LTV
    history_bounds = completed_sales.aggregate(
        earliest=Min("sold_at"),
        latest=Max("sold_at"),
        total_revenue=Sum("net_amount"),
        total_orders=Count("id"),
    )
    earliest_date = history_bounds["earliest"]
    latest_date = history_bounds["latest"]
    history_span_days = (latest_date - earliest_date).days if (earliest_date and latest_date) else 0

    # Clientes ativos no período e no período anterior
    curr_customer_ids = set(
        completed_sales.filter(sold_at__gte=start_date, sold_at__lte=end_date)
        .values_list("customer_id", flat=True)
        .distinct()
    )
    prev_customer_ids = set(
        completed_sales.filter(sold_at__gte=prev_start, sold_at__lte=prev_end)
        .values_list("customer_id", flat=True)
        .distinct()
    )

    active_customers_count = len(curr_customer_ids)

    # Novos clientes (primeira compra registrada no período)
    new_customers_count = Customer.unscoped.filter(
        organization_id=organization_id,
        deleted_at__isnull=True,
        id__in=curr_customer_ids,
        first_purchase_at__gte=start_date,
        first_purchase_at__lte=end_date,
    ).count()

    # Agregação por cliente até end_date para RFM, recorrência e frequência
    per_customer_qs = (
        completed_sales.filter(sold_at__lte=end_date)
        .values("customer_id", "customer__name", "customer__email", "customer__segment_tag")
        .annotate(
            frequency=Count("id"),
            monetary=Sum("net_amount"),
            last_purchase=Max("sold_at"),
            first_purchase=Min("sold_at"),
        )
        .order_by("-monetary")
    )

    customer_rows = list(per_customer_qs)
    total_identified_customers = len(customer_rows)

    recurring_customers_count = sum(
        1
        for r in customer_rows
        if r["customer_id"] in curr_customer_ids and int(r["frequency"]) >= 2
    )

    # Frequência média no período
    curr_orders_count = completed_sales.filter(
        sold_at__gte=start_date, sold_at__lte=end_date
    ).count()
    purchase_frequency = (
        round(curr_orders_count / active_customers_count, 2) if active_customers_count > 0 else 0.0
    )

    # Retenção e Churn estimado
    retention_rate_pct: float | None = None
    estimated_churn_rate_pct: float | None = None
    if len(prev_customer_ids) > 0:
        retained = len(curr_customer_ids.intersection(prev_customer_ids))
        retention = ((Decimal(retained) / Decimal(len(prev_customer_ids))) * Decimal("100")).quantize(
            Decimal("0.01")
        )
        retention_rate_pct = float(retention)
        estimated_churn_rate_pct = float((Decimal("100.00") - retention).quantize(Decimal("0.01")))

    # LTV Estimado com guarda obrigatória de histórico mínimo
    total_hist_revenue = _q2(history_bounds["total_revenue"])
    ltv_reliable = history_span_days >= cycle_cfg.min_history_days_for_ltv and total_identified_customers > 0
    estimated_ltv: float | None = None
    ltv_note = (
        f"Histórico disponível de {history_span_days} dias é inferior ao mínimo de "
        f"{cycle_cfg.min_history_days_for_ltv} dias exigido para estimar LTV com segurança."
    )
    if total_identified_customers > 0:
        raw_ltv = (total_hist_revenue / Decimal(total_identified_customers)).quantize(Decimal("0.01"))
        estimated_ltv = float(raw_ltv)
        if ltv_reliable:
            ltv_note = (
                f"Receita média acumulada por cliente sobre janela histórica observada de {history_span_days} dias."
            )

    # Segmentação RFM interpretável
    avg_monetary = (
        (total_hist_revenue / Decimal(total_identified_customers))
        if total_identified_customers > 0
        else Decimal("0.00")
    )

    segment_buckets: dict[str, dict[str, Any]] = {
        "HIGH_VALUE": {"code": "HIGH_VALUE", "label": "Clientes de Alto Valor", "count": 0, "revenue": Decimal("0.00")},
        "FREQUENT": {"code": "FREQUENT", "label": "Clientes Frequentes", "count": 0, "revenue": Decimal("0.00")},
        "RECENT": {"code": "RECENT", "label": "Clientes Recentes", "count": 0, "revenue": Decimal("0.00")},
        "AT_RISK": {"code": "AT_RISK", "label": "Clientes em Risco de Inatividade", "count": 0, "revenue": Decimal("0.00")},
        "INACTIVE": {"code": "INACTIVE", "label": "Clientes Inativos", "count": 0, "revenue": Decimal("0.00")},
    }

    recencies: list[int] = []
    customer_profiles: list[dict[str, Any]] = []

    for row in customer_rows:
        recency_days = max((end_date - row["last_purchase"]).days, 0)
        recencies.append(recency_days)
        freq = int(row["frequency"])
        mon = _q2(row["monetary"])

        seg_code, seg_label = _assign_rfm_segment(
            recency_days=recency_days,
            frequency=freq,
            monetary=mon,
            avg_monetary=avg_monetary,
            expected_days=cycle_cfg.expected_repurchase_days,
            at_risk_days=cycle_cfg.at_risk_days,
            inactive_days=cycle_cfg.inactive_days,
        )
        segment_buckets[seg_code]["count"] += 1
        segment_buckets[seg_code]["revenue"] += mon

        customer_profiles.append(
            {
                "customer_id": str(row["customer_id"]),
                "name": row["customer__name"],
                "email": row["customer__email"],
                "segment_code": seg_code,
                "segment_label": seg_label,
                "recency_days": recency_days,
                "frequency": freq,
                "monetary_total": float(mon),
                "last_purchase_at": row["last_purchase"].isoformat(),
            }
        )

    avg_recency_days = round(sum(recencies) / len(recencies), 1) if recencies else None

    segments_summary = [
        {
            "code": b["code"],
            "label": b["label"],
            "count": b["count"],
            "revenue": float(_q2(b["revenue"])),
            "share_pct": round((b["count"] / total_identified_customers) * 100, 2)
            if total_identified_customers > 0
            else 0.0,
        }
        for b in segment_buckets.values()
    ]

    return {
        "period": {
            "start_date": start_date.isoformat(),
            "end_date": end_date.isoformat(),
        },
        "cycle_config": {
            "id": str(cycle_cfg.id),
            "segment_name": cycle_cfg.segment_name,
            "expected_repurchase_days": cycle_cfg.expected_repurchase_days,
            "at_risk_days": cycle_cfg.at_risk_days,
            "inactive_days": cycle_cfg.inactive_days,
            "min_history_days_for_ltv": cycle_cfg.min_history_days_for_ltv,
        },
        "kpis": {
            "total_identified_customers": total_identified_customers,
            "active_customers": active_customers_count,
            "new_customers": new_customers_count,
            "recurring_customers": recurring_customers_count,
            "purchase_frequency": purchase_frequency,
            "average_recency_days": avg_recency_days,
            "retention_rate_pct": retention_rate_pct,
            "estimated_churn_rate_pct": estimated_churn_rate_pct,
            "estimated_ltv": estimated_ltv,
            "ltv_is_reliable": ltv_reliable,
            "ltv_note": ltv_note,
            "history_span_days": history_span_days,
        },
        "rfm_segments": segments_summary,
        "top_customers": customer_profiles[:25],
    }
