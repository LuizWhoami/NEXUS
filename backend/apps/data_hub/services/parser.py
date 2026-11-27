import csv
import hashlib
import io
import os
from typing import Any
import pandas as pd
from django.conf import settings
from rest_framework.exceptions import ValidationError

ALLOWED_EXTENSIONS = {".csv", ".xlsx"}


def compute_bytes_sha256(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


def validate_uploaded_file(uploaded_file) -> tuple[str, bytes]:
    filename = getattr(uploaded_file, "name", "") or ""
    ext = os.path.splitext(filename)[1].lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise ValidationError(
            {"file": f"Formato não suportado ('{ext}'). Envie apenas arquivos .csv ou .xlsx."}
        )

    max_bytes = getattr(settings, "MAX_UPLOAD_SIZE_MB", 25) * 1024 * 1024
    if uploaded_file.size > max_bytes:
        raise ValidationError(
            {"file": f"Arquivo excede o limite máximo de {settings.MAX_UPLOAD_SIZE_MB} MB."}
        )

    raw_bytes = uploaded_file.read()
    uploaded_file.seek(0)
    if not raw_bytes:
        raise ValidationError({"file": "O arquivo enviado está vazio."})

    return ext.lstrip(".").upper(), raw_bytes


def _decode_csv_bytes(raw_bytes: bytes) -> str:
    for encoding in ("utf-8-sig", "utf-8", "latin-1"):
        try:
            return raw_bytes.decode(encoding)
        except UnicodeDecodeError:
            continue
    return raw_bytes.decode("utf-8", errors="replace")


def _detect_csv_delimiter(sample_text: str) -> str:
    try:
        dialect = csv.Sniffer().sniff(sample_text[:4096], delimiters=";,\t|")
        return dialect.delimiter
    except csv.Error:
        first_line = sample_text.splitlines()[0] if sample_text.splitlines() else ""
        return ";" if first_line.count(";") >= first_line.count(",") else ","


def _infer_column_type(values: list[Any]) -> str:
    non_empty = [str(v).strip() for v in values if v is not None and str(v).strip() != ""]
    if not non_empty:
        return "empty"

    sample = non_empty[:50]
    numeric_hits = 0
    date_hits = 0

    for item in sample:
        cleaned_num = item.replace("R$", "").replace("$", "").replace(" ", "")
        if "," in cleaned_num and "." in cleaned_num:
            cleaned_num = cleaned_num.replace(".", "").replace(",", ".")
        elif "," in cleaned_num:
            cleaned_num = cleaned_num.replace(",", ".")
        try:
            float(cleaned_num)
            numeric_hits += 1
            continue
        except ValueError:
            pass

        if len(item) >= 8 and any(sep in item for sep in ("-", "/")):
            is_iso = len(item) >= 10 and item[4] in ("-", "/") and item[:4].isdigit()
            parsed = pd.to_datetime(item, errors="coerce", dayfirst=not is_iso)
            if pd.notna(parsed):
                date_hits += 1

    ratio = len(sample)
    if numeric_hits / ratio >= 0.8:
        return "numeric"
    if date_hits / ratio >= 0.8:
        return "date"
    return "text"


def parse_tabular_bytes(raw_bytes: bytes, file_format: str) -> dict[str, Any]:
    """
    Lê CSV ou XLSX sem descartar linhas vazias intermediárias na contagem real,
    preservando todos os valores como strings limpas para auditoria e validação controlada.
    """
    fmt = file_format.upper()
    if fmt == "CSV":
        text = _decode_csv_bytes(raw_bytes)
        delimiter = _detect_csv_delimiter(text)
        df = pd.read_csv(
            io.StringIO(text),
            sep=delimiter,
            dtype=str,
            keep_default_na=False,
        )
    elif fmt == "XLSX":
        df = pd.read_excel(
            io.BytesIO(raw_bytes),
            engine="openpyxl",
            dtype=str,
            keep_default_na=False,
        )
    else:
        raise ValidationError({"file": f"Formato inválido: {file_format}"})

    # Normaliza cabeçalhos mantendo unicidade caso planilha tenha colunas duplicadas
    raw_cols = [str(c).strip() if str(c).strip() else f"coluna_{idx + 1}" for idx, c in enumerate(df.columns)]
    seen: dict[str, int] = {}
    unique_cols: list[str] = []
    for col in raw_cols:
        if col in seen:
            seen[col] += 1
            unique_cols.append(f"{col}_{seen[col]}")
        else:
            seen[col] = 1
            unique_cols.append(col)
    df.columns = unique_cols

    # Remove apenas linhas 100% em branco
    df = df[df.apply(lambda r: any(str(v).strip() != "" for v in r), axis=1)].reset_index(drop=True)

    if df.empty:
        raise ValidationError({"file": "Nenhuma linha com dados encontrada no arquivo."})

    records: list[dict[str, str]] = []
    for row in df.to_dict(orient="records"):
        records.append({k: str(v).strip() for k, v in row.items()})

    total_rows = len(records)
    column_stats: dict[str, dict[str, Any]] = {}
    for col in unique_cols:
        col_values = [r[col] for r in records]
        non_empty_count = sum(1 for v in col_values if v != "")
        completeness = round((non_empty_count / total_rows) * 100, 2) if total_rows else 0.0
        column_stats[col] = {
            "inferred_type": _infer_column_type(col_values),
            "non_empty_count": non_empty_count,
            "missing_count": total_rows - non_empty_count,
            "completeness_pct": completeness,
            "sample_values": [v for v in col_values if v != ""][:3],
        }

    return {
        "detected_columns": unique_cols,
        "column_stats": column_stats,
        "total_rows": total_rows,
        "preview_rows": records[:20],
        "records": records,
    }
