import os
import uuid
from decimal import Decimal
from django.conf import settings
from django.db import models
from apps.core.models import TenantAwareModel


def import_upload_path(instance, filename: str) -> str:
    ext = os.path.splitext(filename)[1].lower()
    return f"imports/{instance.organization_id}/{uuid.uuid4()}{ext}"


class DataSource(TenantAwareModel):
    class SourceType(models.TextChoices):
        CSV = "CSV", "Arquivo CSV"
        XLSX = "XLSX", "Planilha Excel (XLSX)"
        MANUAL = "MANUAL", "Entrada Manual"
        API = "API", "API REST Externa"

    class TargetDomain(models.TextChoices):
        TRANSACTIONS = "TRANSACTIONS", "Transações Financeiras (Receitas/Despesas)"
        SALES = "SALES", "Vendas e Pedidos"
        CUSTOMERS = "CUSTOMERS", "Cadastro de Clientes"

    name = models.CharField(max_length=150)
    source_type = models.CharField(
        max_length=20,
        choices=SourceType.choices,
        default=SourceType.CSV,
    )
    target_domain = models.CharField(
        max_length=25,
        choices=TargetDomain.choices,
        default=TargetDomain.TRANSACTIONS,
    )
    description = models.CharField(max_length=255, blank=True, default="")
    config = models.JSONField(default=dict, blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["organization", "name"],
                condition=models.Q(deleted_at__isnull=True),
                name="uq_datasource_org_name",
            )
        ]

    def __str__(self):
        return f"{self.name} ({self.source_type})"


class ImportMapping(TenantAwareModel):
    data_source = models.ForeignKey(
        DataSource,
        on_delete=models.CASCADE,
        related_name="mappings",
    )
    name = models.CharField(max_length=120, default="Padrão")
    target_domain = models.CharField(
        max_length=25,
        choices=DataSource.TargetDomain.choices,
    )
    column_map = models.JSONField(default=dict)
    transforms = models.JSONField(default=dict, blank=True)
    is_default = models.BooleanField(default=True)

    class Meta:
        ordering = ["-updated_at"]

    def __str__(self):
        return f"Mapping {self.name} -> {self.target_domain}"


class ImportJob(TenantAwareModel):
    class Status(models.TextChoices):
        UPLOADED = "UPLOADED", "1. Arquivo Recebido"
        PREVIEWED = "PREVIEWED", "2. Pré-visualizado"
        MAPPED = "MAPPED", "3. Mapeado"
        VALIDATED = "VALIDATED", "4. Validado (Pronto para Confirmar)"
        NEEDS_REVIEW = "NEEDS_REVIEW", "4b. Inconsistências Detectadas"
        PROCESSING = "PROCESSING", "5. Processando"
        COMPLETED = "COMPLETED", "6. Concluído"
        FAILED = "FAILED", "Falhou"

    data_source = models.ForeignKey(
        DataSource,
        on_delete=models.CASCADE,
        related_name="import_jobs",
    )
    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="import_jobs",
    )
    target_domain = models.CharField(
        max_length=25,
        choices=DataSource.TargetDomain.choices,
    )
    file = models.FileField(upload_to=import_upload_path, null=True, blank=True)
    original_filename = models.CharField(max_length=255)
    file_format = models.CharField(max_length=16)
    file_hash = models.CharField(max_length=64, db_index=True)
    file_size_bytes = models.BigIntegerField(default=0)
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.UPLOADED,
        db_index=True,
    )

    detected_columns = models.JSONField(default=list, blank=True)
    column_stats = models.JSONField(default=dict, blank=True)
    preview_rows = models.JSONField(default=list, blank=True)
    applied_mapping = models.JSONField(default=dict, blank=True)
    applied_transforms = models.JSONField(default=dict, blank=True)

    total_rows = models.IntegerField(default=0)
    valid_rows = models.IntegerField(default=0)
    invalid_rows = models.IntegerField(default=0)
    duplicate_rows = models.IntegerField(default=0)
    imported_rows = models.IntegerField(default=0)

    error_summary = models.JSONField(default=list, blank=True)
    started_at = models.DateTimeField(null=True, blank=True)
    finished_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["organization", "-created_at"]),
            models.Index(fields=["organization", "file_hash"]),
            models.Index(fields=["organization", "status"]),
        ]

    def __str__(self):
        return f"ImportJob {self.original_filename} [{self.status}]"


class RawRecord(TenantAwareModel):
    """
    Preserva os dados brutos exatos da linha importada, o resultado normalizado
    após mapeamento/transformações, erros de validação e sinalização de duplicidade.
    """

    import_job = models.ForeignKey(
        ImportJob,
        on_delete=models.CASCADE,
        related_name="raw_records",
    )
    row_number = models.PositiveIntegerField()
    external_id = models.CharField(max_length=128, blank=True, default="", db_index=True)
    row_hash = models.CharField(max_length=64, db_index=True)
    raw_payload = models.JSONField(default=dict)
    normalized_payload = models.JSONField(default=dict, blank=True)
    validation_errors = models.JSONField(default=list, blank=True)
    is_valid = models.BooleanField(default=False, db_index=True)
    is_duplicate = models.BooleanField(default=False, db_index=True)
    duplicate_reason = models.CharField(max_length=120, blank=True, default="")
    is_committed = models.BooleanField(default=False, db_index=True)

    class Meta:
        ordering = ["row_number"]
        constraints = [
            models.UniqueConstraint(
                fields=["import_job", "row_number"],
                name="uq_rawrecord_job_rownum",
            )
        ]
        indexes = [
            models.Index(fields=["organization", "import_job", "is_valid"]),
            models.Index(fields=["organization", "row_hash"]),
        ]

    def __str__(self):
        return f"Job {self.import_job_id} - Linha {self.row_number}"


class DataQualityReport(TenantAwareModel):
    """
    Relatório auditável de qualidade de dados com metodologia documentada em docs/DATA_IMPORT.md.
    """

    import_job = models.OneToOneField(
        ImportJob,
        on_delete=models.CASCADE,
        related_name="quality_report",
    )
    overall_score = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal("0.00"))
    completeness_score = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal("0.00"))
    validity_score = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal("0.00"))
    uniqueness_score = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal("0.00"))
    consistency_score = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal("0.00"))

    methodology_version = models.CharField(max_length=32, default="DQS-v1.0")
    weights = models.JSONField(default=dict)
    missing_fields_breakdown = models.JSONField(default=dict)
    validation_issues_breakdown = models.JSONField(default=dict)
    recommendations = models.JSONField(default=list)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"DQS {self.overall_score}% (Job {self.import_job_id})"
