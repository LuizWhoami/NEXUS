from datetime import date, timedelta
from decimal import Decimal
from typing import Any
from django.db.models import Count, Sum
from django.db.models.functions import TruncMonth
from apps.business.models import Product, SalesItem, SalesRecord


def _q2(val: Decimal | None) -> Decimal:
    return (val or Decimal("0.00")).quantize(Decimal("0.01"))


def compute_commercial_intelligence(
    *,
    organization_id,
    start_date: date,
    end_date: date,
    category_id: str | None = None,
) -> dict[str, Any]:
    span_days = max((end_date - start_date).days + 1, 1)
    prev_end = start_date - timedelta(days=1)
    prev_start = prev_end - timedelta(days=span_days - 1)

    base_qs = SalesRecord.unscoped.filter(
        organization_id=organization_id,
        deleted_at__isnull=True,
    )
    if category_id:
        base_qs = base_qs.filter(category_id=category_id)

    curr_all_qs = base_qs.filter(sold_at__gte=start_date, sold_at__lte=end_date)
    curr_completed = curr_all_qs.filter(status=SalesRecord.Status.COMPLETED)

    prev_completed = base_qs.filter(
        sold_at__gte=prev_start,
        sold_at__lte=prev_end,
        status=SalesRecord.Status.COMPLETED,
    )

    curr_agg = curr_completed.aggregate(
        gross=Sum("gross_amount"),
        net=Sum("net_amount"),
        volume=Count("id"),
    )
    prev_agg = prev_completed.aggregate(
        net=Sum("net_amount"),
        volume=Count("id"),
    )

    total_sales_amount = _q2(curr_agg["net"])
    gross_sales_amount = _q2(curr_agg["gross"])
    sales_volume = int(curr_agg["volume"] or 0)
    prev_sales_amount = _q2(prev_agg["net"])

    avg_ticket: float | None = None
    if sales_volume > 0:
        avg_ticket = float((total_sales_amount / Decimal(sales_volume)).quantize(Decimal("0.01")))

    commercial_growth_pct: float | None = None
    if prev_sales_amount > Decimal("0.00"):
        growth = (((total_sales_amount - prev_sales_amount) / prev_sales_amount) * Decimal("100")).quantize(
            Decimal("0.01")
        )
        commercial_growth_pct = float(growth)

    # Taxa de conversão: só calcula quando há registros não concluídos (funil/oportunidades)
    total_opportunities = curr_all_qs.count()
    non_completed_count = curr_all_qs.exclude(status=SalesRecord.Status.COMPLETED).count()
    conversion_rate_pct: float | None = None
    conversion_note = "Dados de funil insuficientes (apenas vendas concluídas foram importadas)."
    if total_opportunities > 0 and non_completed_count > 0:
        conv = ((Decimal(sales_volume) / Decimal(total_opportunities)) * Decimal("100")).quantize(
            Decimal("0.01")
        )
        conversion_rate_pct = float(conv)
        conversion_note = f"Calculada sobre {total_opportunities} pedidos/oportunidades registrados no período."

    # Receita por categoria
    cat_qs = (
        curr_completed.values("category__id", "category__name")
        .annotate(revenue=Sum("net_amount"), volume=Count("id"))
        .order_by("-revenue")
    )
    revenue_by_category = []
    for row in cat_qs:
        rev = _q2(row["revenue"])
        share = (
            float(((rev / total_sales_amount) * Decimal("100")).quantize(Decimal("0.01")))
            if total_sales_amount > Decimal("0.00")
            else 0.0
        )
        revenue_by_category.append(
            {
                "category_id": str(row["category__id"]) if row["category__id"] else None,
                "category_name": row["category__name"] or "Sem Categoria",
                "revenue": float(rev),
                "volume": int(row["volume"]),
                "share_pct": share,
            }
        )

    # Série temporal de vendas por mês
    period_qs = (
        curr_completed.annotate(month=TruncMonth("sold_at"))
        .values("month")
        .annotate(revenue=Sum("net_amount"), volume=Count("id"))
        .order_by("month")
    )
    revenue_by_period = [
        {
            "period": row["month"].strftime("%Y-%m"),
            "revenue": float(_q2(row["revenue"])),
            "volume": int(row["volume"]),
        }
        for row in period_qs
    ]

    # Top Produtos e Top Serviços via SalesItem
    items_base = SalesItem.unscoped.filter(
        organization_id=organization_id,
        deleted_at__isnull=True,
        sales_record__status=SalesRecord.Status.COMPLETED,
        sales_record__sold_at__gte=start_date,
        sales_record__sold_at__lte=end_date,
    )
    if category_id:
        items_base = items_base.filter(sales_record__category_id=category_id)

    def _top_items(item_type: str | None = None):
        qs = items_base
        if item_type:
            qs = qs.filter(product__item_type=item_type)
        rows = (
            qs.values("item_name", "product__item_type")
            .annotate(total_revenue=Sum("total_price"), total_quantity=Sum("quantity"), orders=Count("id"))
            .order_by("-total_revenue")[:10]
        )
        return [
            {
                "name": r["item_name"],
                "item_type": r["product__item_type"] or Product.ItemType.PRODUCT,
                "revenue": float(_q2(r["total_revenue"])),
                "quantity": float(r["total_quantity"] or 0),
                "orders": int(r["orders"]),
            }
            for r in rows
        ]

    top_products = _top_items(Product.ItemType.PRODUCT)
    top_services = _top_items(Product.ItemType.SERVICE)

    # Desempenho por vendedor (quando disponível na base)
    salesperson_qs = (
        curr_completed.exclude(salesperson="")
        .values("salesperson")
        .annotate(revenue=Sum("net_amount"), volume=Count("id"))
        .order_by("-revenue")[:10]
    )
    by_salesperson = [
        {
            "salesperson": r["salesperson"],
            "revenue": float(_q2(r["revenue"])),
            "volume": int(r["volume"]),
            "average_ticket": float((_q2(r["revenue"]) / Decimal(r["volume"])).quantize(Decimal("0.01"))),
        }
        for r in salesperson_qs
    ]

    return {
        "period": {
            "start_date": start_date.isoformat(),
            "end_date": end_date.isoformat(),
        },
        "kpis": {
            "gross_sales_amount": float(gross_sales_amount),
            "total_sales_amount": float(total_sales_amount),
            "sales_volume": sales_volume,
            "average_ticket": avg_ticket,
            "commercial_growth_pct": commercial_growth_pct,
            "conversion_rate_pct": conversion_rate_pct,
            "conversion_note": conversion_note,
        },
        "revenue_by_category": revenue_by_category,
        "revenue_by_period": revenue_by_period,
        "top_products": top_products,
        "top_services": top_services,
        "by_salesperson": by_salesperson,
    }
