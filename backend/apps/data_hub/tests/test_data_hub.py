from decimal import Decimal
import io
from django.core.files.uploadedfile import SimpleUploadedFile
import openpyxl
import pytest
from rest_framework.test import APIClient
from apps.business.models import Transaction
from apps.identity.models import User
from apps.identity.services import create_organization_with_owner


@pytest.mark.django_db
class TestDataHubPipeline:
    def setup_method(self):
        self.client = APIClient()
        self.user_a = User.objects.create_user(
            email="ops@alpha.io",
            full_name="Ops Alpha",
            password="StrongPassword#2026",
        )
        self.org_a, _ = create_organization_with_owner(owner=self.user_a, name="Alpha Tech")

        login = self.client.post(
            "/api/v1/auth/login/",
            {"email": "ops@alpha.io", "password": "StrongPassword#2026"},
            format="json",
        )
        self.token_a = login.data["access"]
        self.client.credentials(
            HTTP_AUTHORIZATION=f"Bearer {self.token_a}",
            HTTP_X_ORGANIZATION_ID=str(self.org_a.id),
        )

    def _create_source(self, name="ERP Financeiro", source_type="CSV", target_domain="TRANSACTIONS"):
        res = self.client.post(
            "/api/v1/data-sources/",
            {
                "name": name,
                "source_type": source_type,
                "target_domain": target_domain,
            },
            format="json",
        )
        assert res.status_code == 201
        return res.data["id"]

    def test_full_csv_import_workflow_and_idempotency(self):
        source_id = self._create_source()

        csv_content = (
            "codigo;tipo;valor;data_competencia;data_pagamento;categoria;cliente\n"
            "TX-001;RECEITA;1.500,50;10/11/2026;12/11/2026;Assinaturas;Empresa X\n"
            "TX-002;DESPESA;450,00;11/11/2026;11/11/2026;Infraestrutura Cloud;AWS\n"
            "TX-003;RECEITA;2.300,00;15/11/2026;;Consultoria;Empresa Y\n"
        ).encode("utf-8")

        upload_file = SimpleUploadedFile("financeiro_nov.csv", csv_content, content_type="text/csv")
        upload_res = self.client.post(
            "/api/v1/imports/upload/",
            {"data_source_id": source_id, "file": upload_file},
            format="multipart",
        )
        assert upload_res.status_code == 201
        job_id = upload_res.data["import_job"]["id"]
        suggested = upload_res.data["suggested_mapping"]
        assert suggested["codigo"] == "external_id"
        assert suggested["valor"] == "amount"

        # Mapeamento & Validação
        map_res = self.client.post(
            f"/api/v1/imports/{job_id}/map-and-validate/",
            {"column_map": suggested, "save_as_default": True},
            format="json",
        )
        assert map_res.status_code == 200
        assert map_res.data["status"] == "VALIDATED"
        assert map_res.data["valid_rows"] == 3
        assert Decimal(map_res.data["quality_report"]["overall_score"]) == Decimal("100.00")

        # Confirmação
        confirm_res = self.client.post(
            f"/api/v1/imports/{job_id}/confirm/",
            {"commit_valid_only": False},
            format="json",
        )
        assert confirm_res.status_code == 200
        assert confirm_res.data["status"] == "COMPLETED"
        assert confirm_res.data["imported_rows"] == 3

        # Verifica separação competência vs caixa no banco
        txs = list(Transaction.unscoped.filter(organization=self.org_a).order_by("external_id"))
        assert len(txs) == 3
        assert txs[0].amount == Decimal("1500.50")
        assert txs[0].status == "PAID"
        assert txs[2].status == "PENDING"
        assert txs[2].settlement_date is None

        # Reimportar o mesmo arquivo deve sinalizar 100% de duplicidade e bloquear importação silenciosa
        upload_file_2 = SimpleUploadedFile("financeiro_nov.csv", csv_content, content_type="text/csv")
        upload_res_2 = self.client.post(
            "/api/v1/imports/upload/",
            {"data_source_id": source_id, "file": upload_file_2},
            format="multipart",
        )
        job_id_2 = upload_res_2.data["import_job"]["id"]
        map_res_2 = self.client.post(
            f"/api/v1/imports/{job_id_2}/map-and-validate/",
            {"column_map": upload_res_2.data["suggested_mapping"]},
            format="json",
        )
        assert map_res_2.data["status"] == "NEEDS_REVIEW"
        assert map_res_2.data["duplicate_rows"] == 3

        blocked_confirm = self.client.post(
            f"/api/v1/imports/{job_id_2}/confirm/",
            {"commit_valid_only": False},
            format="json",
        )
        assert blocked_confirm.status_code == 400
        assert Transaction.unscoped.filter(organization=self.org_a).count() == 3

    def test_xlsx_upload_with_inconsistencies_and_partial_commit(self):
        source_id = self._create_source(name="Planilha Vendas", source_type="XLSX", target_domain="SALES")

        wb = openpyxl.Workbook()
        ws = wb.active
        ws.append(["pedido", "data_venda", "valor_bruto", "desconto", "cliente", "produto"])
        ws.append(["PED-10", "2026-11-20", "1000.00", "100.00", "Cliente 1", "Plano Pro"])
        ws.append(["PED-11", "data-invalida", "500.00", "0", "Cliente 2", "Plano Basic"])
        buf = io.BytesIO()
        wb.save(buf)
        buf.seek(0)

        xlsx_file = SimpleUploadedFile(
            "vendas.xlsx",
            buf.read(),
            content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
        up = self.client.post(
            "/api/v1/imports/upload/",
            {"data_source_id": source_id, "file": xlsx_file},
            format="multipart",
        )
        assert up.status_code == 201
        job_id = up.data["import_job"]["id"]

        val_res = self.client.post(
            f"/api/v1/imports/{job_id}/map-and-validate/",
            {"column_map": up.data["suggested_mapping"]},
            format="json",
        )
        assert val_res.data["status"] == "NEEDS_REVIEW"
        assert val_res.data["valid_rows"] == 1
        assert val_res.data["invalid_rows"] == 1

        # Confirma apenas linhas válidas explicitamente
        conf = self.client.post(
            f"/api/v1/imports/{job_id}/confirm/",
            {"commit_valid_only": True},
            format="json",
        )
        assert conf.status_code == 200
        assert conf.data["imported_rows"] == 1

    def test_structured_api_ingest_and_cross_tenant_isolation(self):
        source_id = self._create_source(name="API Webhook", source_type="API", target_domain="CUSTOMERS")
        ingest_res = self.client.post(
            f"/api/v1/data-sources/{source_id}/ingest/",
            {
                "records": [
                    {
                        "external_id": "CUST-99",
                        "name": "Indústrias Orion",
                        "email": "contato@orion.com.br",
                        "document": "12.345.678/0001-90",
                    }
                ]
            },
            format="json",
        )
        assert ingest_res.status_code == 201
        assert ingest_res.data["imported_rows"] == 1

        # Cria segunda organização (Org B) e verifica isolamento total
        user_b = User.objects.create_user(
            email="admin@beta.io",
            full_name="Admin Beta",
            password="StrongPassword#2026",
        )
        org_b, _ = create_organization_with_owner(owner=user_b, name="Beta Corp")
        login_b = self.client.post(
            "/api/v1/auth/login/",
            {"email": "admin@beta.io", "password": "StrongPassword#2026"},
            format="json",
        )
        self.client.credentials(
            HTTP_AUTHORIZATION=f"Bearer {login_b.data['access']}",
            HTTP_X_ORGANIZATION_ID=str(org_b.id),
        )

        list_sources_b = self.client.get("/api/v1/data-sources/")
        assert list_sources_b.status_code == 200
        assert list_sources_b.data["count"] == 0

        idor_res = self.client.get(f"/api/v1/data-sources/{source_id}/")
        assert idor_res.status_code == 404
