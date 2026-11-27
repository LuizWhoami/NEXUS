from datetime import date, timedelta
from decimal import Decimal
from typing import Any
from django.db.models import Sum
from django.db.models.functions import TruncMonth
from apps.business.models import SalesRecord, Transaction


def _q2(val: Decimal | None) -> Decimal:
    return (val or Decimal("0.00")).quantize(Decimal("0.01"))


def _pct_variation(current: Decimal, previous: Decimal) -> float | None:
    if previous is None or previous == Decimal("0.00"):
        return None
    diff = ((current - previous) / abs(previous)) * Decimal("100")
    return float(diff.quantize(Decimal("0.01")))


def _compute_window_accrual(
    organization_id,
    start_date: date,
    end_date: date,
    category_id: str | None = None,
) -> dict[str, Any]:
    tx_qs = Transaction.unscoped.filter(
        organization_id=organization_id,
        deleted_at__isnull=True,
        accrual_date__gte=start_date,
        accrual_date__lte=end_date,
    ).exclude(status=Transaction.Status.CANCELLED)

    if category_id:
        tx_qs = tx_qs.filter(category_id=category_id)

    tx_rev = tx_qs.filter(entry_type=Transaction.EntryType.REVENUE).aggregate(
        total=Sum("amount")
    )["total"]
    tx_exp = tx_qs.filter(entry_type=Transaction.EntryType.EXPENSE).aggregate(
        total=Sum("amount")
    )["total"]

    sales_qs = SalesRecord.unscoped.filter(
        organization_id=organization_id,
        deleted_at__isnull=True,
        status=SalesRecord.Status.COMPLETED,
        sold_at__gte=start_date,
        sold_at__lte=end_date,
    )
    if category_id:
        sales_qs = sales_qs.filter(category_id=category_id)

    sales_agg = sales_qs.aggregate(
        gross=Sum("gross_amount"),
        discounts=Sum("discount_amount"),
        net=Sum("net_amount"),
    )

    # Evita dupla contagem: usa Transaction como fonte contábil primária;
    # se não houver lançamentos de receita em Transaction, utiliza SalesRecord.
    if tx_rev is not None and tx_rev > Decimal("0.00"):
        gross_revenue = _q2(tx_rev)
        discounts = _q2(sales_agg["discounts"])
        net_revenue = _q2(max(Decimal("0.00"), gross_revenue - discounts))
        revenue_source = "TRANSACTIONS"
    elif sales_agg["gross"] is not None:
        gross_revenue = _q2(sales_agg["gross"])
        discounts = _q2(sales_agg["discounts"])
        net_revenue = _q2(sales_agg["net"])
        revenue_source = "SALES_FALLBACK"
    else:
        gross_revenue = Decimal("0.00")
        discounts = Decimal("0.00")
        net_revenue = Decimal("0.00")
        revenue_source = "NONE"

    expenses = _q2(tx_exp)
    operating_result = _q2(net_revenue - expenses)

    operating_margin_pct: float | None = None
    net_margin_pct: float | None = None
    if net_revenue > Decimal("0.00"):
        margin = ((operating_result / net_revenue) * Decimal("100")).quantize(Decimal("0.01"))
        operating_margin_pct = float(margin)
        net_margin_pct = float(margin)

    # Ponto de equilíbrio estimado (cobertura mínima das despesas incorridas)
    estimated_break_even = expenses

    return {
        "gross_revenue": gross_revenue,
        "discounts": discounts,
        "net_revenue": net_revenue,
        "expenses": expenses,
        "operating_result": operating_result,
        "operating_margin_pct": operating_margin_pct,
        "net_margin_pct": net_margin_pct,
        "estimated_break_even": estimated_break_even,
        "revenue_source": revenue_source,
    }


def _compute_window_cash(
    organization_id,
    start_date: date,
    end_date: date,
    category_id: str | None = None,
) -> dict[str, Any]:
    paid_qs = Transaction.unscoped.filter(
        organization_id=organization_id,
        deleted_at__isnull=True,
        status=Transaction.Status.PAID,
        settlement_date__isnull=False,
        settlement_date__gte=start_date,
        settlement_date__lte=end_date,
    )
    if category_id:
        paid_qs = paid_qs.filter(category_id=category_id)

    inflows = _q2(
        paid_qs.filter(entry_type=Transaction.EntryType.REVENUE).aggregate(total=Sum("amount"))[
            "total"
        ]
    )
    outflows = _q2(
        paid_qs.filter(entry_type=Transaction.EntryType.EXPENSE).aggregate(total=Sum("amount"))[
            "total"
        ]
    )
    net_cash_flow = _q2(inflows - outflows)

    # Posição aberta atual (Contas a Receber e Contas a Pagar)
    open_qs = Transaction.unscoped.filter(
        organization_id=organization_id,
        deleted_at__isnull=True,
        status__in=[Transaction.Status.PENDING, Transaction.Status.OVERDUE],
    )
    if category_id:
        open_qs = open_qs.filter(category_id=category_id)

    ar_total = _q2(
        open_qs.filter(entry_type=Transaction.EntryType.REVENUE).aggregate(total=Sum("amount"))[
            "total"
        ]
    )
    ar_overdue = _q2(
        open_qs.filter(
            entry_type=Transaction.EntryType.REVENUE,
            status=Transaction.Status.OVERDUE,
        ).aggregate(total=Sum("amount"))["total"]
    )
    ap_total = _q2(
        open_qs.filter(entry_type=Transaction.EntryType.EXPENSE).aggregate(total=Sum("amount"))[
            "total"
        ]
    )
    ap_overdue = _q2(
        open_qs.filter(
            entry_type=Transaction.EntryType.EXPENSE,
            status=Transaction.Status.OVERDUE,
        ).aggregate(total=Sum("amount"))["total"]
    )

    return {
        "cash_inflows": inflows,
        "cash_outflows": outflows,
        "net_cash_flow": net_cash_flow,
        "accounts_receivable": ar_total,
        "accounts_receivable_overdue": ar_overdue,
        "accounts_payable": ap_total,
        "accounts_payable_overdue": ap_overdue,
    }


def compute_financial_intelligence(
    *,
    organization_id,
    start_date: date,
    end_date: date,
    category_id: str | None = None,
) -> dict[str, Any]:
    span_days = max((end_date - start_date).days + 1, 1)
    prev_end = start_date - timedelta(days=1)
    prev_start = prev_end - timedelta(days=span_days - 1)

    curr_accrual = _compute_window_accrual(organization_id, start_date, end_date, category_id)
    prev_accrual = _compute_window_accrual(organization_id, prev_start, prev_end, category_id)
    curr_cash = _compute_window_cash(organization_id, start_date, end_date, category_id)

    # Série mensal: Competência vs. Caixa
    tx_base = Transaction.unscoped.filter(
        organization_id=organization_id,
        deleted_at__isnull=True,
    ).exclude(status=Transaction.Status.CANCELLED)
    if category_id:
        tx_base = tx_base.filter(category_id=category_id)

    accrual_monthly_qs = (
        tx_base.filter(accrual_date__gte=start_date, accrual_date__lte=end_date)
        .annotate(month=TruncMonth("accrual_date"))
        .values("month", "entry_type")
        .annotate(total=Sum("amount"))
        .order_by("month")
    )

    cash_monthly_qs = (
        tx_base.filter(
            status=Transaction.Status.PAID,
            settlement_date__isnull=False,
            settlement_date__gte=start_date,
            settlement_date__lte=end_date,
        )
        .annotate(month=TruncMonth("settlement_date"))
        .values("month", "entry_type")
        .annotate(total=Sum("amount"))
        .order_by("month")
    )

    monthly_map: dict[str, dict[str, Any]] = {}
    for row in accrual_monthly_qs:
        m_key = row["month"].strftime("%Y-%m")
        entry = monthly_map.setdefault(
            m_key,
            {
                "month": m_key,
                "accrual_revenue": Decimal("0.00"),
                "accrual_expenses": Decimal("0.00"),
                "operating_result": Decimal("0.00"),
                "cash_inflows": Decimal("0.00"),
                "cash_outflows": Decimal("0.00"),
                "net_cash_flow": Decimal("0.00"),
            },
        )
        if row["entry_type"] == Transaction.EntryType.REVENUE:
            entry["accrual_revenue"] += _q2(row["total"])
        else:
            entry["accrual_expenses"] += _q2(row["total"])

    for row in cash_monthly_qs:
        m_key = row["month"].strftime("%Y-%m")
        entry = monthly_map.setdefault(
            m_key,
            {
                "month": m_key,
                "accrual_revenue": Decimal("0.00"),
                "accrual_expenses": Decimal("0.00"),
                "operating_result": Decimal("0.00"),
                "cash_inflows": Decimal("0.00"),
                "cash_outflows": Decimal("0.00"),
                "net_cash_flow": Decimal("0.00"),
            },
        )
        if row["entry_type"] == Transaction.EntryType.REVENUE:
            entry["cash_inflows"] += _q2(row["total"])
        else:
            entry["cash_outflows"] += _q2(row["total"])

    monthly_series = []
    for m_key in sorted(monthly_map.keys()):
        item = monthly_map[m_key]
        op_res = _q2(item["accrual_revenue"] - item["accrual_expenses"])
        net_cf = _q2(item["cash_inflows"] - item["cash_outflows"])
        monthly_series.append(
            {
                "month": m_key,
                "accrual_revenue": float(item["accrual_revenue"]),
                "accrual_expenses": float(item["accrual_expenses"]),
                "operating_result": float(op_res),
                "cash_inflows": float(item["cash_inflows"]),
                "cash_outflows": float(item["cash_outflows"]),
                "net_cash_flow": float(net_cf),
            }
        )

    # Distribuição de despesas por categoria
    expense_by_cat_qs = (
        tx_base.filter(
            entry_type=Transaction.EntryType.EXPENSE,
            accrual_date__gte=start_date,
            accrual_date__lte=end_date,
        )
        .values("category__name")
        .annotate(total=Sum("amount"))
        .order_by("-total")
    )
    total_exp = curr_accrual["expenses"]
    cost_distribution = []
    for row in expense_by_cat_qs:
        val = _q2(row["total"])
        share = float(((val / total_exp) * Decimal("100")).quantize(Decimal("0.01"))) if total_exp > 0 else 0.0
        cost_distribution.append(
            {
                "category": row["category__name"] or "Sem Categoria",
                "amount": float(val),
                "share_pct": share,
            }
        )

    return {
        "period": {
            "start_date": start_date.isoformat(),
            "end_date": end_date.isoformat(),
            "previous_start_date": prev_start.isoformat(),
            "previous_end_date": prev_end.isoformat(),
        },
        "accrual": {
            "gross_revenue": float(curr_accrual["gross_revenue"]),
            "discounts": float(curr_accrual["discounts"]),
            "net_revenue": float(curr_accrual["net_revenue"]),
            "expenses": float(curr_accrual["expenses"]),
            "operating_result": float(curr_accrual["operating_result"]),
            "operating_margin_pct": curr_accrual["operating_margin_pct"],
            "net_margin_pct": curr_accrual["net_margin_pct"],
            "estimated_break_even": float(curr_accrual["estimated_break_even"]),
            "revenue_variation_pct": _pct_variation(
                curr_accrual["net_revenue"], prev_accrual["net_revenue"]
            ),
            "expenses_variation_pct": _pct_variation(
                curr_accrual["expenses"], prev_accrual["expenses"]
            ),
            "result_variation_pct": _pct_variation(
                curr_accrual["operating_result"], prev_accrual["operating_result"]
            ),
            "revenue_source": curr_accrual["revenue_source"],
        },
        "cash": {
            "cash_inflows": float(curr_cash["cash_inflows"]),
            "cash_outflows": float(curr_cash["cash_outflows"]),
            "net_cash_flow": float(curr_cash["net_cash_flow"]),
            "accounts_receivable": float(curr_cash["accounts_receivable"]),
            "accounts_receivable_overdue": float(curr_cash["accounts_receivable_overdue"]),
            "accounts_payable": float(curr_cash["accounts_payable"]),
            "accounts_payable_overdue": float(curr_cash["accounts_payable_overdue"]),
        },
        "monthly_series": monthly_series,
        "cost_distribution": cost_distribution,
        "methodology": {
            "accrual_rule": "Receitas e despesas reconhecidas por accrual_date (fato gerador), excluindo canceladas.",
            "cash_rule": "Fluxo de caixa apurado exclusivamente por lançamentos com status PAID e settlement_date.",
            "break_even_note": "Estimativa baseada na cobertura das despesas registradas no período.",
        },
    }


def simulate_financial_scenario(
    *,
    base_net_revenue: Decimal,
    base_expenses: Decimal,
    revenue_delta_pct: Decimal,
    expense_delta_pct: Decimal,
) -> dict[str, Any]:
    projected_revenue = _q2(base_net_revenue * (Decimal("1") + (revenue_delta_pct / Decimal("100"))))
    projected_expenses = _q2(base_expenses * (Decimal("1") + (expense_delta_pct / Decimal("100"))))
    projected_result = _q2(projected_revenue - projected_expenses)
    projected_margin = (
        float(((projected_result / projected_revenue) * Decimal("100")).quantize(Decimal("0.01")))
        if projected_revenue > Decimal("0.00")
        else None
    )
    return {
        "baseline": {
            "net_revenue": float(_q2(base_net_revenue)),
            "expenses": float(_q2(base_expenses)),
            "operating_result": float(_q2(base_net_revenue - base_expenses)),
        },
        "assumptions": {
            "revenue_delta_pct": float(revenue_delta_pct),
            "expense_delta_pct": float(expense_delta_pct),
        },
        "projected": {
            "net_revenue": float(projected_revenue),
            "expenses": float(projected_expenses),
            "operating_result": float(projected_result),
            "operating_margin_pct": projected_margin,
        },
    }
