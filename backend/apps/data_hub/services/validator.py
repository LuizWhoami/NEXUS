from datetime import date, datetime
from decimal import Decimal, InvalidOperation
import hashlib
import json
import re
from typing import Any
from apps.business.models import Customer, SalesRecord, Transaction
from apps.data_hub.services.schemas import DOMAIN_SCHEMAS


ENTRY_TYPE_ALIASES = {
    "REVENUE": "REVENUE",
    "RECEITA": "REVENUE",
    "ENTRADA": "REVENUE",
    "CREDITO": "REVENUE",
    "CRÉDITO": "REVENUE",
    "VENDA": "REVENUE",
    "EXPENSE": "EXPENSE",
    "DESPESA": "EXPENSE",
    "SAIDA": "EXPENSE",
    "SAÍDA": "EXPENSE",
    "DEBITO": "EXPENSE",
    "DÉBITO": "EXPENSE",
    "CUSTO": "EXPENSE",
}

TX_STATUS_ALIASES = {
    "PAID": "PAID",
    "PAGO": "PAID",
    "LIQUIDADO": "PAID",
    "RECEBIDO": "PAID",
    "CONCLUIDO": "PAID",
    "CONCLUÍDO": "PAID",
    "PENDING": "PENDING",
    "PENDENTE": "PENDING",
    "ABERTO": "PENDING",
    "EM ABERTO": "PENDING",
    "OVERDUE": "OVERDUE",
    "VENCIDO": "OVERDUE",
    "ATRASADO": "OVERDUE",
    "CANCELLED": "CANCELLED",
    "CANCELADO": "CANCELLED",
}

SALES_STATUS_ALIASES = {
    "COMPLETED": "COMPLETED",
    "CONCLUIDA": "COMPLETED",
    "CONCLUÍDA": "COMPLETED",
    "PAGA": "COMPLETED",
    "FINALIZADA": "COMPLETED",
    "PENDING": "PENDING",
    "PENDENTE": "PENDING",
    "CANCELLED": "CANCELLED",
    "CANCELADA": "CANCELLED",
    "REFUNDED": "REFUNDED",
    "ESTORNADA": "REFUNDED",
}


def parse_decimal_value(raw: Any) -> Decimal | None:
    if raw is None:
        return None
    if isinstance(raw, Decimal):
        return raw
    if isinstance(raw, (int, float)):
        return Decimal(str(raw))

    text = str(raw).strip()
    if not text:
        return None

    # Remove símbolos monetários e espaços
    text = re.sub(r"[R$\s€£]", "", text)
    # Suporta formato brasileiro (1.234,56) e americano (1,234.56 ou 1234.56)
    if "," in text and "." in text:
        if text.rfind(",") > text.rfind("."):
            text = text.replace(".", "").replace(",", ".")
        else:
            text = text.replace(",", "")
    elif "," in text:
        text = text.replace(",", ".")

    try:
        return Decimal(text)
    except InvalidOperation:
        return None


def parse_date_value(raw: Any) -> date | None:
    if raw is None:
        return None
    if isinstance(raw, datetime):
        return raw.date()
    if isinstance(raw, date):
        return raw

    text = str(raw).strip()
    if not text:
        return None

    # Remove parte de hora se vier timestamp ISO ou BR ("2026-11-26 14:30:00" ou "26/11/2026 14:30")
    date_part = text.split("T")[0].split(" ")[0].strip()

    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y", "%Y/%m/%d", "%d.%m.%Y"):
        try:
            return datetime.strptime(date_part, fmt).date()
        except ValueError:
            continue
    return None


def compute_row_hash(payload: dict[str, Any]) -> str:
    canonical = json.dumps(payload, sort_keys=True, ensure_ascii=False, default=str)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _existing_external_ids(organization_id, data_source_id, target_domain: str) -> set[str]:
    if target_domain == "TRANSACTIONS":
        qs = Transaction.unscoped.filter(
            organization_id=organization_id,
            data_source_id=data_source_id,
            deleted_at__isnull=True,
        )
        return set(qs.values_list("external_id", flat=True))
    if target_domain == "SALES":
        qs = SalesRecord.unscoped.filter(
            organization_id=organization_id,
            data_source_id=data_source_id,
            deleted_at__isnull=True,
        )
        return set(qs.values_list("external_id", flat=True))
    if target_domain == "CUSTOMERS":
        qs = Customer.unscoped.filter(
            organization_id=organization_id,
            data_source_id=data_source_id,
            deleted_at__isnull=True,
        ).exclude(external_id="")
        return set(qs.values_list("external_id", flat=True))
    return set()


def validate_and_score_rows(
    *,
    raw_rows: list[dict[str, Any]],
    column_map: dict[str, str],
    target_domain: str,
    organization_id,
    data_source_id,
) -> dict[str, Any]:
    """
    Aplica o mapeamento, valida tipos/regras de negócio, detecta duplicidades internas e
    contra a base histórica e calcula o Data Quality Score (DQS-v1.0).
    """
    specs = DOMAIN_SCHEMAS.get(target_domain, ())
    required_keys = [s.key for s in specs if s.required]
    reverse_map = {target: source for source, target in column_map.items() if target}

    existing_ids = _existing_external_ids(organization_id, data_source_id, target_domain)
    seen_ids_in_batch: set[str] = set()
    seen_hashes_in_batch: set[str] = set()

    evaluated_rows: list[dict[str, Any]] = []
    missing_fields_counter: dict[str, int] = {k: 0 for k in required_keys}
    issues_counter: dict[str, int] = {}

    total_required_cells = len(raw_rows) * max(len(required_keys), 1)
    filled_required_cells = 0
    valid_count = 0
    unique_count = 0
    consistent_count = 0

    for idx, raw_row in enumerate(raw_rows, start=1):
        mapped: dict[str, Any] = {}
        for target_key in [s.key for s in specs]:
            src_col = reverse_map.get(target_key)
            val = raw_row.get(src_col, "") if src_col else raw_row.get(target_key, "")
            mapped[target_key] = str(val).strip() if val is not None else ""

        errors: list[dict[str, str]] = []
        consistency_ok = True

        # 1. Completude dos campos obrigatórios
        for req_key in required_keys:
            if mapped.get(req_key, "") != "":
                filled_required_cells += 1
            else:
                missing_fields_counter[req_key] = missing_fields_counter.get(req_key, 0) + 1
                errors.append(
                    {
                        "field": req_key,
                        "code": "required_missing",
                        "message": f"Campo obrigatório '{req_key}' ausente.",
                    }
                )

        normalized: dict[str, Any] = {}

        # 2. Validação específica por domínio
        if target_domain == "TRANSACTIONS":
            raw_type = mapped.get("entry_type", "").upper()
            norm_type = ENTRY_TYPE_ALIASES.get(raw_type)
            if raw_type and not norm_type:
                errors.append(
                    {
                        "field": "entry_type",
                        "code": "invalid_enum",
                        "message": f"Tipo de lançamento inválido: '{raw_type}'. Use REVENUE ou EXPENSE.",
                    }
                )
            normalized["entry_type"] = norm_type or ""

            amount = parse_decimal_value(mapped.get("amount"))
            if mapped.get("amount") != "" and amount is None:
                errors.append(
                    {
                        "field": "amount",
                        "code": "invalid_decimal",
                        "message": f"Valor numérico inválido: '{mapped.get('amount')}'.",
                    }
                )
            elif amount is not None and amount <= Decimal("0.00"):
                consistency_ok = False
                errors.append(
                    {
                        "field": "amount",
                        "code": "non_positive_amount",
                        "message": "O valor do lançamento deve ser maior que zero.",
                    }
                )
            normalized["amount"] = str(amount.quantize(Decimal("0.01"))) if amount is not None else None

            accrual_dt = parse_date_value(mapped.get("accrual_date"))
            if mapped.get("accrual_date") != "" and accrual_dt is None:
                errors.append(
                    {
                        "field": "accrual_date",
                        "code": "invalid_date",
                        "message": f"Data de competência inválida: '{mapped.get('accrual_date')}'.",
                    }
                )
            normalized["accrual_date"] = accrual_dt.isoformat() if accrual_dt else None

            settlement_dt = parse_date_value(mapped.get("settlement_date"))
            if mapped.get("settlement_date") != "" and settlement_dt is None:
                errors.append(
                    {
                        "field": "settlement_date",
                        "code": "invalid_date",
                        "message": f"Data de liquidação inválida: '{mapped.get('settlement_date')}'.",
                    }
                )
            normalized["settlement_date"] = settlement_dt.isoformat() if settlement_dt else None

            due_dt = parse_date_value(mapped.get("due_date"))
            if mapped.get("due_date") != "" and due_dt is None:
                errors.append(
                    {
                        "field": "due_date",
                        "code": "invalid_date",
                        "message": f"Data de vencimento inválida: '{mapped.get('due_date')}'.",
                    }
                )
            normalized["due_date"] = due_dt.isoformat() if due_dt else None

            raw_status = mapped.get("status", "").upper()
            if raw_status:
                norm_status = TX_STATUS_ALIASES.get(raw_status)
                if not norm_status:
                    errors.append(
                        {
                            "field": "status",
                            "code": "invalid_enum",
                            "message": f"Status inválido: '{raw_status}'.",
                        }
                    )
                normalized["status"] = norm_status or "PENDING"
            else:
                normalized["status"] = "PAID" if settlement_dt else "PENDING"

            # Regra de consistência: se PAID sem settlement_date, assume accrual_date;
            # se settlement_date < accrual_date (muito anterior), sinaliza inconsistência
            if accrual_dt and settlement_dt and settlement_dt < accrual_dt:
                consistency_ok = False
                errors.append(
                    {
                        "field": "settlement_date",
                        "code": "inconsistent_dates",
                        "message": "Data de liquidação anterior à data de competência.",
                    }
                )

            normalized["category"] = mapped.get("category", "")
            normalized["customer_name"] = mapped.get("customer_name", "")
            normalized["description"] = mapped.get("description", "")

        elif target_domain == "SALES":
            sold_dt = parse_date_value(mapped.get("sold_at"))
            if mapped.get("sold_at") != "" and sold_dt is None:
                errors.append(
                    {
                        "field": "sold_at",
                        "code": "invalid_date",
                        "message": f"Data da venda inválida: '{mapped.get('sold_at')}'.",
                    }
                )
            normalized["sold_at"] = sold_dt.isoformat() if sold_dt else None

            gross = parse_decimal_value(mapped.get("gross_amount"))
            if mapped.get("gross_amount") != "" and gross is None:
                errors.append(
                    {
                        "field": "gross_amount",
                        "code": "invalid_decimal",
                        "message": f"Valor bruto inválido: '{mapped.get('gross_amount')}'.",
                    }
                )
            elif gross is not None and gross < Decimal("0.00"):
                consistency_ok = False
                errors.append(
                    {
                        "field": "gross_amount",
                        "code": "negative_amount",
                        "message": "Valor bruto não pode ser negativo.",
                    }
                )

            discount = parse_decimal_value(mapped.get("discount_amount"))
            if mapped.get("discount_amount") != "" and discount is None:
                errors.append(
                    {
                        "field": "discount_amount",
                        "code": "invalid_decimal",
                        "message": f"Desconto inválido: '{mapped.get('discount_amount')}'.",
                    }
                )
            discount = discount if discount is not None else Decimal("0.00")

            net = parse_decimal_value(mapped.get("net_amount"))
            if mapped.get("net_amount") != "" and net is None:
                errors.append(
                    {
                        "field": "net_amount",
                        "code": "invalid_decimal",
                        "message": f"Valor líquido inválido: '{mapped.get('net_amount')}'.",
                    }
                )

            if gross is not None:
                if net is None:
                    net = gross - discount
                if net > gross or discount < Decimal("0.00"):
                    consistency_ok = False
                    errors.append(
                        {
                            "field": "net_amount",
                            "code": "inconsistent_amounts",
                            "message": "Valor líquido não pode ser superior ao valor bruto.",
                        }
                    )

            normalized["gross_amount"] = str(gross.quantize(Decimal("0.01"))) if gross is not None else None
            normalized["discount_amount"] = str(discount.quantize(Decimal("0.01")))
            normalized["net_amount"] = str(net.quantize(Decimal("0.01"))) if net is not None else None

            raw_status = mapped.get("status", "").upper()
            if raw_status:
                norm_status = SALES_STATUS_ALIASES.get(raw_status)
                if not norm_status:
                    errors.append(
                        {
                            "field": "status",
                            "code": "invalid_enum",
                            "message": f"Status de venda inválido: '{raw_status}'.",
                        }
                    )
                normalized["status"] = norm_status or "COMPLETED"
            else:
                normalized["status"] = "COMPLETED"

            qty = parse_decimal_value(mapped.get("quantity"))
            if mapped.get("quantity") != "" and (qty is None or qty <= Decimal("0")):
                errors.append(
                    {
                        "field": "quantity",
                        "code": "invalid_quantity",
                        "message": "Quantidade deve ser numérica e maior que zero.",
                    }
                )
            normalized["quantity"] = str((qty or Decimal("1")).quantize(Decimal("0.0001")))

            for str_field in (
                "customer_external_id",
                "customer_name",
                "customer_email",
                "category",
                "product_name",
                "salesperson",
                "channel",
            ):
                normalized[str_field] = mapped.get(str_field, "")

        elif target_domain == "CUSTOMERS":
            normalized["name"] = mapped.get("name", "")
            email_val = mapped.get("email", "").lower()
            if email_val and "@" not in email_val:
                errors.append(
                    {
                        "field": "email",
                        "code": "invalid_email",
                        "message": f"E-mail inválido: '{email_val}'.",
                    }
                )
            normalized["email"] = email_val
            normalized["document"] = mapped.get("document", "")
            normalized["segment_tag"] = mapped.get("segment_tag", "")

        # 3. Identificador externo & Detecção de duplicidade
        row_hash = compute_row_hash(raw_row)
        ext_id = mapped.get("external_id", "").strip()
        if not ext_id:
            ext_id = f"auto_{row_hash[:24]}"
        normalized["external_id"] = ext_id

        is_duplicate = False
        duplicate_reason = ""
        if ext_id in existing_ids:
            is_duplicate = True
            duplicate_reason = "Registro já importado anteriormente nesta fonte de dados."
        elif ext_id in seen_ids_in_batch or row_hash in seen_hashes_in_batch:
            is_duplicate = True
            duplicate_reason = "Linha duplicada dentro do próprio arquivo."

        seen_ids_in_batch.add(ext_id)
        seen_hashes_in_batch.add(row_hash)

        for err in errors:
            issues_counter[err["code"]] = issues_counter.get(err["code"], 0) + 1

        is_valid = len(errors) == 0
        if is_valid:
            valid_count += 1
        if not is_duplicate:
            unique_count += 1
        if consistency_ok:
            consistent_count += 1

        evaluated_rows.append(
            {
                "row_number": idx,
                "external_id": ext_id,
                "row_hash": row_hash,
                "raw_payload": raw_row,
                "normalized_payload": normalized,
                "validation_errors": errors,
                "is_valid": is_valid,
                "is_duplicate": is_duplicate,
                "duplicate_reason": duplicate_reason,
            }
        )

    total = max(len(raw_rows), 1)
    completeness_score = round((filled_required_cells / total_required_cells) * 100, 2) if required_keys else 100.0
    validity_score = round((valid_count / total) * 100, 2)
    uniqueness_score = round((unique_count / total) * 100, 2)
    consistency_score = round((consistent_count / total) * 100, 2)

    overall_score = round(
        (0.30 * completeness_score)
        + (0.35 * validity_score)
        + (0.20 * uniqueness_score)
        + (0.15 * consistency_score),
        2,
    )

    recommendations: list[str] = []
    if completeness_score < 95:
        recommendations.append("Preencha todos os campos obrigatórios na origem antes de reimportar.")
    if uniqueness_score < 100:
        recommendations.append("Remova linhas repetidas ou utilize IDs externos únicos por registro.")
    if consistency_score < 100:
        recommendations.append("Revise datas de liquidação anteriores à competência ou descontos maiores que o valor bruto.")
    if not recommendations:
        recommendations.append("Excelente qualidade estrutural. Dados prontos para análises financeiras e preditivas.")

    return {
        "rows": evaluated_rows,
        "summary": {
            "total_rows": len(raw_rows),
            "valid_rows": valid_count,
            "invalid_rows": len(raw_rows) - valid_count,
            "duplicate_rows": len(raw_rows) - unique_count,
        },
        "quality": {
            "overall_score": Decimal(str(overall_score)),
            "completeness_score": Decimal(str(completeness_score)),
            "validity_score": Decimal(str(validity_score)),
            "uniqueness_score": Decimal(str(uniqueness_score)),
            "consistency_score": Decimal(str(consistency_score)),
            "weights": {
                "completeness": 0.30,
                "validity": 0.35,
                "uniqueness": 0.20,
                "consistency": 0.15,
            },
            "missing_fields_breakdown": {k: v for k, v in missing_fields_counter.items() if v > 0},
            "validation_issues_breakdown": issues_counter,
            "recommendations": recommendations,
        },
    }
