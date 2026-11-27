from datetime import date
from decimal import Decimal
import pytest
from rest_framework.test import APIClient
from apps.business.models import Category, Customer, Product, SalesItem, SalesRecord, Transaction
from apps.data_hub.models import DataSource
from apps.identity.models import User
from apps.identity.services import create_organization_with_owner


@pytest.mark.django_db
class TestAnalyticsEngine:
    def setup_method(self):
        self.client = APIClient()
        self.user = User.objects.create_user(
            email="cfo@nexus-analytics.io",
            full_name="CFO Nexus",
            password="StrongPassword#2026",
        )
        self.org, _ = create_organization_with_owner(owner=self.user, name="Nexus Analytics Corp")

        login = self.client.post(
            "/api/v1/auth/login/",
            {"email": "cfo@nexus-analytics.io", "password": "StrongPassword#2026"},
            format="json",
        )
        self.client.credentials(
            HTTP_AUTHORIZATION=f"Bearer {login.data['access']}",
            HTTP_X_ORGANIZATION_ID=str(self.org.id),
        )
        self.source = DataSource.unscoped.create(
            organization=self.org,
            name="Base Auditada",
            source_type="MANUAL",
            target_domain="TRANSACTIONS",
        )

    def test_accrual_vs_cash_separation_and_financial_formulas(self):
        cat_rev = Category.unscoped.create(
            organization=self.org, name="Assinaturas SaaS", category_type="REVENUE"
        )
        cat_exp = Category.unscoped.create(
            organization=self.org, name="Infraestrutura", category_type="EXPENSE"
        )

        # Receita 1: faturada em Nov/2026 e paga em Nov/2026 (R$ 10.000)
        Transaction.unscoped.create(
            organization=self.org,
            data_source=self.source,
            category=cat_rev,
            external_id="REV-1",
            source_hash="h1",
            entry_type="REVENUE",
            status="PAID",
            amount=Decimal("10000.00"),
            accrual_date=date(2026, 11, 5),
            settlement_date=date(2026, 11, 10),
        )
        # Receita 2: faturada em Nov/2026, mas PENDING (Contas a Receber R$ 5.000)
        Transaction.unscoped.create(
            organization=self.org,
            data_source=self.source,
            category=cat_rev,
            external_id="REV-2",
            source_hash="h2",
            entry_type="REVENUE",
            status="PENDING",
            amount=Decimal("5000.00"),
            accrual_date=date(2026, 11, 15),
            due_date=date(2026, 12, 15),
            settlement_date=None,
        )
        # Despesa 1: incorrida em Nov/2026 e paga em Nov/2026 (R$ 4.000)
        Transaction.unscoped.create(
            organization=self.org,
            data_source=self.source,
            category=cat_exp,
            external_id="EXP-1",
            source_hash="h3",
            entry_type="EXPENSE",
            status="PAID",
            amount=Decimal("4000.00"),
            accrual_date=date(2026, 11, 8),
            settlement_date=date(2026, 11, 12),
        )
        # Despesa 2: incorrida em Nov/2026, vencida (Contas a Pagar R$ 2.000)
        Transaction.unscoped.create(
            organization=self.org,
            data_source=self.source,
            category=cat_exp,
            external_id="EXP-2",
            source_hash="h4",
            entry_type="EXPENSE",
            status="OVERDUE",
            amount=Decimal("2000.00"),
            accrual_date=date(2026, 11, 20),
            due_date=date(2026, 11, 25),
            settlement_date=None,
        )

        res = self.client.get(
            "/api/v1/financial/summary/?start_date=2026-11-01&end_date=2026-11-30"
        )
        assert res.status_code == 200
        accrual = res.data["accrual"]
        cash = res.data["cash"]

        # Competência: Receita = 15.000, Despesas = 6.000, Resultado = 9.000, Margem = 60%
        assert accrual["gross_revenue"] == 15000.0
        assert accrual["net_revenue"] == 15000.0
        assert accrual["expenses"] == 6000.0
        assert accrual["operating_result"] == 9000.0
        assert accrual["operating_margin_pct"] == 60.0

        # Caixa: Entradas = 10.000, Saídas = 4.000, Fluxo Líquido = 6.000
        assert cash["cash_inflows"] == 10000.0
        assert cash["cash_outflows"] == 4000.0
        assert cash["net_cash_flow"] == 6000.0
        assert cash["accounts_receivable"] == 5000.0
        assert cash["accounts_payable"] == 2000.0
        assert cash["accounts_payable_overdue"] == 2000.0

        # Simulação de cenário (+10% receita, -5% despesas)
        sim_res = self.client.post(
            "/api/v1/financial/simulate/",
            {
                "start_date": "2026-11-01",
                "end_date": "2026-11-30",
                "revenue_delta_pct": "10.00",
                "expense_delta_pct": "-5.00",
            },
            format="json",
        )
        assert sim_res.status_code == 200
        assert sim_res.data["projected"]["net_revenue"] == 16500.0
        assert sim_res.data["projected"]["expenses"] == 5700.0
        assert sim_res.data["projected"]["operating_result"] == 10800.0

    def test_rfm_segmentation_ltv_guard_and_commercial_kpis(self):
        c1 = Customer.unscoped.create(
            organization=self.org,
            name="Cliente Campeão",
            email="c1@empresa.com",
            first_purchase_at=date(2026, 10, 1),
            last_purchase_at=date(2026, 11, 25),
        )
        c2 = Customer.unscoped.create(
            organization=self.org,
            name="Cliente Antigo",
            email="c2@empresa.com",
            first_purchase_at=date(2026, 6, 1),
            last_purchase_at=date(2026, 6, 15),
        )
        prod = Product.unscoped.create(
            organization=self.org,
            name="Consultoria Estratégica",
            item_type="SERVICE",
            unit_price=Decimal("2000.00"),
        )

        # C1 faz 3 compras recentes
        for idx, dt in enumerate([date(2026, 10, 1), date(2026, 11, 10), date(2026, 11, 25)], start=1):
            sale = SalesRecord.unscoped.create(
                organization=self.org,
                data_source=self.source,
                customer=c1,
                external_id=f"S-C1-{idx}",
                source_hash=f"sc1-{idx}",
                sold_at=dt,
                gross_amount=Decimal("2000.00"),
                discount_amount=Decimal("0.00"),
                net_amount=Decimal("2000.00"),
                status="COMPLETED",
            )
            SalesItem.unscoped.create(
                organization=self.org,
                sales_record=sale,
                product=prod,
                item_name=prod.name,
                quantity=Decimal("1.0000"),
                unit_price=Decimal("2000.00"),
                total_price=Decimal("2000.00"),
            )

        # C2 comprou há mais de 150 dias -> INACTIVE (> 120d)
        SalesRecord.unscoped.create(
            organization=self.org,
            data_source=self.source,
            customer=c2,
            external_id="S-C2-1",
            source_hash="sc2-1",
            sold_at=date(2026, 6, 15),
            gross_amount=Decimal("500.00"),
            discount_amount=Decimal("0.00"),
            net_amount=Decimal("500.00"),
            status="COMPLETED",
        )

        cust_res = self.client.get(
            "/api/v1/customers/summary/?start_date=2026-11-01&end_date=2026-11-30"
        )
        assert cust_res.status_code == 200
        kpis = cust_res.data["kpis"]
        assert kpis["active_customers"] == 1
        assert kpis["recurring_customers"] == 1
        assert kpis["ltv_is_reliable"] is True  # Junho a Novembro > 90 dias

        segments = {s["code"]: s["count"] for s in cust_res.data["rfm_segments"]}
        assert segments["HIGH_VALUE"] == 1
        assert segments["INACTIVE"] == 1

        # Performance & Top Services + Guarda de taxa de conversão
        perf_res = self.client.get(
            "/api/v1/performance/summary/?start_date=2026-11-01&end_date=2026-11-30"
        )
        assert perf_res.status_code == 200
        assert perf_res.data["kpis"]["sales_volume"] == 2
        assert perf_res.data["kpis"]["total_sales_amount"] == 4000.0
        assert perf_res.data["kpis"]["conversion_rate_pct"] is None
        assert len(perf_res.data["top_services"]) == 1
        assert perf_res.data["top_services"][0]["name"] == "Consultoria Estratégica"

    def test_overview_persists_metric_snapshots_and_isolates_tenants(self):
        ov_res = self.client.get(
            "/api/v1/analytics/overview/?start_date=2026-11-01&end_date=2026-11-30&persist=true"
        )
        assert ov_res.status_code == 200

        snap_res = self.client.get("/api/v1/analytics/snapshots/")
        assert snap_res.status_code == 200
        assert snap_res.data["count"] > 0

        # Outra organização não enxerga os snapshots
        other_user = User.objects.create_user(
            email="other@org2.io",
            full_name="Other User",
            password="StrongPassword#2026",
        )
        other_org, _ = create_organization_with_owner(owner=other_user, name="Org Dois")
        login2 = self.client.post(
            "/api/v1/auth/login/",
            {"email": "other@org2.io", "password": "StrongPassword#2026"},
            format="json",
        )
        self.client.credentials(
            HTTP_AUTHORIZATION=f"Bearer {login2.data['access']}",
            HTTP_X_ORGANIZATION_ID=str(other_org.id),
        )
        snap_other = self.client.get("/api/v1/analytics/snapshots/")
        assert snap_other.status_code == 200
        assert snap_other.data["count"] == 0
