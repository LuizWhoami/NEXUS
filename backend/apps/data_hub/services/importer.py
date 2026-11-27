from datetime import date
from decimal import Decimal
from typing import Any
from django.core.files.base import ContentFile
from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError
from apps.business.models import (
    Category,
    Customer,
    Product,
    SalesItem,
    SalesRecord,
    Transaction,
    hash_pii_document,
)
from apps.data_hub.models import DataQualityReport, DataSource, ImportJob, ImportMapping, RawRecord
from apps.data_hub.services.parser import (
    compute_bytes_sha256,
    parse_tabular_bytes,
    validate_uploaded_file,
)
from apps.data_hub.services.schemas import suggest_column_mapping
from apps.data_hub.services.validator import validate_and_score_rows
from apps.identity.services import record_audit_log


@transaction.atomic
def create_import_from_upload(
    *,
    organization,
    user,
    data_source: DataSource,
    uploaded_file,
    target_domain: str | None = None,
    ip_address: str | None = None,
) -> tuple[ImportJob, dict[str, str]]:
    """
    Executa as Etapas 1 a 4 do pipeline:
    1. Upload & Hash SHA-256
    2. Identificação do formato
    3. Leitura e análise estatística das colunas
    4. Pré-visualização (primeiras 20 linhas) + sugestão de mapeamento
    """
    file_format, raw_bytes = validate_uploaded_file(uploaded_file)
    file_hash = compute_bytes_sha256(raw_bytes)
    parsed = parse_tabular_bytes(raw_bytes, file_format)

    effective_domain = target_domain or data_source.target_domain

    job = ImportJob.objects.create(
        organization=organization,
        data_source=data_source,
        uploaded_by=user,
        target_domain=effective_domain,
        original_filename=uploaded_file.name,
        file_format=file_format,
        file_hash=file_hash,
        file_size_bytes=len(raw_bytes),
        status=ImportJob.Status.PREVIEWED,
        detected_columns=parsed["detected_columns"],
        column_stats=parsed["column_stats"],
        preview_rows=parsed["preview_rows"],
        total_rows=parsed["total_rows"],
    )
    job.file.save(uploaded_file.name, ContentFile(raw_bytes), save=True)

    # Cria RawRecords iniciais para auditoria integral dos dados originais
    raw_objs = [
        RawRecord(
            organization=organization,
            import_job=job,
            row_number=idx,
            row_hash="",
            raw_payload=row,
        )
        for idx, row in enumerate(parsed["records"], start=1)
    ]
    RawRecord.objects.bulk_create(raw_objs, batch_size=1000)

    # Reutiliza mapeamento padrão salvo na fonte de dados, se compatível, ou sugere novo
    saved_mapping = ImportMapping.objects.filter(
        organization=organization,
        data_source=data_source,
        target_domain=effective_domain,
        is_default=True,
    ).first()

    if saved_mapping and any(col in parsed["detected_columns"] for col in saved_mapping.column_map):
        suggested_map = {
            k: v for k, v in saved_mapping.column_map.items() if k in parsed["detected_columns"]
        }
    else:
        suggested_map = suggest_column_mapping(parsed["detected_columns"], effective_domain)

    record_audit_log(
        action="data_hub.file_uploaded",
        resource_type="ImportJob",
        resource_id=str(job.id),
        organization=organization,
        actor=user,
        metadata={
            "filename": job.original_filename,
            "total_rows": job.total_rows,
            "file_hash": file_hash,
        },
        ip_address=ip_address,
    )
    return job, suggested_map


@transaction.atomic
def map_and_validate_import_job(
    *,
    job: ImportJob,
    column_map: dict[str, str],
    save_as_default: bool = False,
    user=None,
) -> ImportJob:
    """
    Executa as Etapas 5 a 8 do pipeline:
    5. Mapeamento de campos
    6. Validação linha a linha
    7. Identificação de duplicidades
    8. Geração do relatório de qualidade e bloqueio preventivo caso haja inconsistências
    """
    if job.status == ImportJob.Status.COMPLETED:
        raise ValidationError({"status": "Esta importação já foi concluída e não pode ser remapeada."})

    raw_qs = list(RawRecord.objects.filter(import_job=job).order_by("row_number"))
    raw_rows = [r.raw_payload for r in raw_qs]

    result = validate_and_score_rows(
        raw_rows=raw_rows,
        column_map=column_map,
        target_domain=job.target_domain,
        organization_id=job.organization_id,
        data_source_id=job.data_source_id,
    )

    for obj, evaluated in zip(raw_qs, result["rows"]):
        obj.external_id = evaluated["external_id"]
        obj.row_hash = evaluated["row_hash"]
        obj.normalized_payload = evaluated["normalized_payload"]
        obj.validation_errors = evaluated["validation_errors"]
        obj.is_valid = evaluated["is_valid"]
        obj.is_duplicate = evaluated["is_duplicate"]
        obj.duplicate_reason = evaluated["duplicate_reason"]

    RawRecord.objects.bulk_update(
        raw_qs,
        [
            "external_id",
            "row_hash",
            "normalized_payload",
            "validation_errors",
            "is_valid",
            "is_duplicate",
            "duplicate_reason",
        ],
        batch_size=1000,
    )

    summary = result["summary"]
    has_issues = summary["invalid_rows"] > 0 or summary["duplicate_rows"] > 0

    job.applied_mapping = column_map
    job.valid_rows = summary["valid_rows"]
    job.invalid_rows = summary["invalid_rows"]
    job.duplicate_rows = summary["duplicate_rows"]
    job.status = ImportJob.Status.NEEDS_REVIEW if has_issues else ImportJob.Status.VALIDATED
    job.error_summary = [
        {
            "row_number": r["row_number"],
            "errors": r["validation_errors"],
            "duplicate_reason": r["duplicate_reason"],
        }
        for r in result["rows"]
        if not r["is_valid"] or r["is_duplicate"]
    ][:50]
    job.save()

    q = result["quality"]
    DataQualityReport.objects.update_or_create(
        import_job=job,
        defaults={
            "organization": job.organization,
            "overall_score": q["overall_score"],
            "completeness_score": q["completeness_score"],
            "validity_score": q["validity_score"],
            "uniqueness_score": q["uniqueness_score"],
            "consistency_score": q["consistency_score"],
            "weights": q["weights"],
            "missing_fields_breakdown": q["missing_fields_breakdown"],
            "validation_issues_breakdown": q["validation_issues_breakdown"],
            "recommendations": q["recommendations"],
        },
    )

    if save_as_default:
        ImportMapping.objects.update_or_create(
            organization=job.organization,
            data_source=job.data_source,
            target_domain=job.target_domain,
            name="Padrão",
            defaults={
                "column_map": column_map,
                "is_default": True,
            },
        )

    return job


def _get_or_create_category(organization, name: str, cat_type: str) -> Category | None:
    cleaned = name.strip()
    if not cleaned:
        return None
    obj, _ = Category.unscoped.get_or_create(
        organization=organization,
        name=cleaned,
        category_type=cat_type,
        deleted_at__isnull=True,
    )
    return obj


def _upsert_customer(
    organization,
    data_source: DataSource,
    *,
    external_id: str = "",
    name: str = "",
    email: str = "",
    document: str = "",
    segment_tag: str = "",
    purchase_date: date | None = None,
) -> Customer | None:
    cleaned_name = name.strip()
    cleaned_email = email.strip().lower()
    cleaned_ext = external_id.strip()
    doc_hash = hash_pii_document(document)

    if not any([cleaned_name, cleaned_email, cleaned_ext, doc_hash]):
        return None

    customer = None
    if cleaned_ext:
        customer = Customer.unscoped.filter(
            organization=organization,
            external_id=cleaned_ext,
            deleted_at__isnull=True,
        ).first()
    if customer is None and cleaned_email:
        customer = Customer.unscoped.filter(
            organization=organization,
            email=cleaned_email,
            deleted_at__isnull=True,
        ).first()
    if customer is None and cleaned_name:
        customer = Customer.unscoped.filter(
            organization=organization,
            name__iexact=cleaned_name,
            deleted_at__isnull=True,
        ).first()

    if customer is None:
        customer = Customer.unscoped.create(
            organization=organization,
            data_source=data_source,
            external_id=cleaned_ext,
            name=cleaned_name or cleaned_email or cleaned_ext,
            email=cleaned_email,
            document_hash=doc_hash,
            segment_tag=segment_tag.strip(),
            first_purchase_at=purchase_date,
            last_purchase_at=purchase_date,
        )
    else:
        updated_fields: list[str] = []
        if cleaned_email and not customer.email:
            customer.email = cleaned_email
            updated_fields.append("email")
        if doc_hash and not customer.document_hash:
            customer.document_hash = doc_hash
            updated_fields.append("document_hash")
        if segment_tag.strip() and not customer.segment_tag:
            customer.segment_tag = segment_tag.strip()
            updated_fields.append("segment_tag")
        if purchase_date:
            if customer.first_purchase_at is None or purchase_date < customer.first_purchase_at:
                customer.first_purchase_at = purchase_date
                updated_fields.append("first_purchase_at")
            if customer.last_purchase_at is None or purchase_date > customer.last_purchase_at:
                customer.last_purchase_at = purchase_date
                updated_fields.append("last_purchase_at")
        if updated_fields:
            customer.save(update_fields=updated_fields + ["updated_at"])

    return customer


@transaction.atomic
def commit_import_job(
    *,
    job: ImportJob,
    commit_valid_only: bool = False,
    user=None,
    ip_address: str | None = None,
) -> ImportJob:
    """
    Executa as Etapas 9 a 11 do pipeline:
    - Bloqueia importação silenciosa se houver erros/duplicidades e commit_valid_only=False.
    - Persiste atomicamente nas entidades operacionais normalizadas.
    """
    if job.status == ImportJob.Status.COMPLETED:
        raise ValidationError({"status": "Esta importação já foi processada."})

    if job.status not in (ImportJob.Status.VALIDATED, ImportJob.Status.NEEDS_REVIEW):
        raise ValidationError(
            {"status": "Execute o mapeamento e a validação antes de confirmar a importação."}
        )

    if job.status == ImportJob.Status.NEEDS_REVIEW and not commit_valid_only:
        raise ValidationError(
            {
                "status": (
                    "Existem registros inválidos ou duplicados. Corrija o mapeamento ou "
                    "confirme explicitamente com commit_valid_only=true para importar apenas linhas válidas e inéditas."
                )
            }
        )

    job.status = ImportJob.Status.PROCESSING
    job.started_at = timezone.now()
    job.save(update_fields=["status", "started_at", "updated_at"])

    eligible_records = list(
        RawRecord.objects.filter(
            import_job=job,
            is_valid=True,
            is_duplicate=False,
            is_committed=False,
        ).order_by("row_number")
    )

    imported_count = 0

    for rec in eligible_records:
        data = rec.normalized_payload
        if job.target_domain == "TRANSACTIONS":
            cat_type = (
                Category.CategoryType.REVENUE
                if data["entry_type"] == "REVENUE"
                else Category.CategoryType.EXPENSE
            )
            category = _get_or_create_category(job.organization, data.get("category", ""), cat_type)
            accrual_dt = date.fromisoformat(data["accrual_date"])
            settlement_dt = (
                date.fromisoformat(data["settlement_date"]) if data.get("settlement_date") else None
            )
            if data["status"] == "PAID" and settlement_dt is None:
                settlement_dt = accrual_dt

            customer = _upsert_customer(
                job.organization,
                job.data_source,
                name=data.get("customer_name", ""),
                purchase_date=accrual_dt if data["entry_type"] == "REVENUE" else None,
            )

            _, created = Transaction.unscoped.get_or_create(
                organization=job.organization,
                data_source=job.data_source,
                external_id=data["external_id"],
                deleted_at__isnull=True,
                defaults={
                    "import_job": job,
                    "category": category,
                    "customer": customer,
                    "source_hash": rec.row_hash,
                    "entry_type": data["entry_type"],
                    "status": data["status"],
                    "amount": Decimal(data["amount"]),
                    "accrual_date": accrual_dt,
                    "due_date": date.fromisoformat(data["due_date"]) if data.get("due_date") else None,
                    "settlement_date": settlement_dt,
                    "description": data.get("description", ""),
                },
            )
            if created:
                imported_count += 1

        elif job.target_domain == "SALES":
            sold_dt = date.fromisoformat(data["sold_at"])
            category = _get_or_create_category(
                job.organization, data.get("category", ""), Category.CategoryType.PRODUCT
            )
            customer = _upsert_customer(
                job.organization,
                job.data_source,
                external_id=data.get("customer_external_id", ""),
                name=data.get("customer_name", ""),
                email=data.get("customer_email", ""),
                purchase_date=sold_dt if data["status"] == "COMPLETED" else None,
            )

            sale, created = SalesRecord.unscoped.get_or_create(
                organization=job.organization,
                data_source=job.data_source,
                external_id=data["external_id"],
                deleted_at__isnull=True,
                defaults={
                    "import_job": job,
                    "customer": customer,
                    "category": category,
                    "source_hash": rec.row_hash,
                    "sold_at": sold_dt,
                    "gross_amount": Decimal(data["gross_amount"]),
                    "discount_amount": Decimal(data["discount_amount"]),
                    "net_amount": Decimal(data["net_amount"]),
                    "status": data["status"],
                    "salesperson": data.get("salesperson", ""),
                    "channel": data.get("channel", ""),
                },
            )
            if created:
                imported_count += 1
                prod_name = data.get("product_name", "").strip()
                if prod_name:
                    qty = Decimal(data.get("quantity", "1.0000"))
                    net_val = Decimal(data["net_amount"])
                    unit_p = (net_val / qty).quantize(Decimal("0.01")) if qty > 0 else net_val
                    product, _ = Product.unscoped.get_or_create(
                        organization=job.organization,
                        name=prod_name,
                        deleted_at__isnull=True,
                        defaults={
                            "category": category,
                            "unit_price": unit_p,
                        },
                    )
                    SalesItem.unscoped.create(
                        organization=job.organization,
                        sales_record=sale,
                        product=product,
                        item_name=prod_name,
                        quantity=qty,
                        unit_price=unit_p,
                        total_price=net_val,
                    )

        elif job.target_domain == "CUSTOMERS":
            customer = _upsert_customer(
                job.organization,
                job.data_source,
                external_id=data.get("external_id", ""),
                name=data.get("name", ""),
                email=data.get("email", ""),
                document=data.get("document", ""),
                segment_tag=data.get("segment_tag", ""),
            )
            if customer is not None:
                imported_count += 1

        rec.is_committed = True

    if eligible_records:
        RawRecord.objects.bulk_update(eligible_records, ["is_committed"], batch_size=1000)

    job.imported_rows = imported_count
    job.status = ImportJob.Status.COMPLETED
    job.finished_at = timezone.now()
    job.save(update_fields=["imported_rows", "status", "finished_at", "updated_at"])

    record_audit_log(
        action="data_hub.import_completed",
        resource_type="ImportJob",
        resource_id=str(job.id),
        organization=job.organization,
        actor=user,
        metadata={
            "target_domain": job.target_domain,
            "imported_rows": imported_count,
            "invalid_rows": job.invalid_rows,
            "duplicate_rows": job.duplicate_rows,
        },
        ip_address=ip_address,
    )
    return job


@transaction.atomic
def ingest_structured_records(
    *,
    organization,
    user,
    data_source: DataSource,
    records: list[dict[str, Any]],
    commit_valid_only: bool = True,
    ip_address: str | None = None,
) -> ImportJob:
    """
    Pipeline para entrada manual ou ingestão via API REST externa usando exatamente
    as mesmas regras de validação, idempotência e qualidade de dados dos arquivos.
    """
    if not records:
        raise ValidationError({"records": "Envie ao menos um registro para ingestão."})

    columns = list(records[0].keys())
    clean_records = [{k: "" if v is None else str(v).strip() for k, v in r.items()} for r in records]
    raw_bytes = str(clean_records).encode("utf-8")

    job = ImportJob.objects.create(
        organization=organization,
        data_source=data_source,
        uploaded_by=user,
        target_domain=data_source.target_domain,
        original_filename=f"api_ingest_{timezone.now().strftime('%Y%m%d_%H%M%S')}.json",
        file_format=data_source.source_type,
        file_hash=compute_bytes_sha256(raw_bytes),
        file_size_bytes=len(raw_bytes),
        status=ImportJob.Status.PREVIEWED,
        detected_columns=columns,
        preview_rows=clean_records[:20],
        total_rows=len(clean_records),
    )

    RawRecord.objects.bulk_create(
        [
            RawRecord(
                organization=organization,
                import_job=job,
                row_number=idx,
                row_hash="",
                raw_payload=row,
            )
            for idx, row in enumerate(clean_records, start=1)
        ],
        batch_size=1000,
    )

    direct_map = {col: col for col in columns}
    job = map_and_validate_import_job(job=job, column_map=direct_map, user=user)
    if job.status == ImportJob.Status.VALIDATED or (
        job.status == ImportJob.Status.NEEDS_REVIEW and commit_valid_only and job.valid_rows > 0
    ):
        job = commit_import_job(
            job=job,
            commit_valid_only=commit_valid_only,
            user=user,
            ip_address=ip_address,
        )
    return job
