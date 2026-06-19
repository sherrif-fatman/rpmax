from __future__ import annotations

import io
import logging
import re
import zipfile
from datetime import date
from typing import Any

import requests
from django.db import transaction
from openpyxl import load_workbook

from nhs_odp.models import (
    BnfSnomedMappingImportBatch,
    BnfSnomedMappingStagingRow,
)

logger = logging.getLogger(__name__)


def _clean(value: Any) -> str:
    if value is None:
        return ""
    return str(value).strip().strip('"')


def _extract_source_month(text: str) -> date | None:
    match = re.search(r"(20\d{2})(\d{2})", text)
    if not match:
        return None
    year = int(match.group(1))
    month = int(match.group(2))
    try:
        return date(year, month, 1)
    except ValueError:
        return None


def _normalise_header(value: Any) -> str:
    return _clean(value).upper()


def _pick(row: dict[str, Any], *names: str) -> str:
    for name in names:
        value = row.get(name.upper())
        if value not in (None, ""):
            return _clean(value)
    return ""


def _flush_stage_rows(rows: list[BnfSnomedMappingStagingRow]) -> int:
    if not rows:
        return 0

    with transaction.atomic():
        BnfSnomedMappingStagingRow.objects.bulk_create(
            rows,
            batch_size=2000,
        )

    return len(rows)


def _find_excel_member(zf: zipfile.ZipFile) -> str:
    candidates = [
        name for name in zf.namelist()
        if name.lower().endswith(".xlsx") and not name.startswith("__MACOSX/")
    ]
    if not candidates:
        raise ValueError("No .xlsx file found inside ZIP")
    return candidates[0]


def stage_bnf_snomed_mapping_from_url(
    *,
    source_url: str,
    batch_label: str | None = None,
    max_rows: int | None = None,
    flush_every_rows: int = 5000,
) -> dict[str, Any]:
    if not source_url:
        raise ValueError("No source URL provided")

    source_month = _extract_source_month(source_url)

    batch = BnfSnomedMappingImportBatch.objects.create(
        source_filename=source_url.rsplit("/", 1)[-1],
        source_month=source_month,
        status="pending",
        notes=batch_label or "",
    )

    total_source_rows = 0
    total_rows_written = 0
    rows_to_create: list[BnfSnomedMappingStagingRow] = []

    try:
        batch.status = "importing"
        batch.save(update_fields=["status", "updated_at"])

        response = requests.get(source_url, timeout=(30, 300))
        response.raise_for_status()

        with zipfile.ZipFile(io.BytesIO(response.content)) as zf:
            excel_member = _find_excel_member(zf)

            with zf.open(excel_member) as excel_file:
                workbook = load_workbook(
                    filename=io.BytesIO(excel_file.read()),
                    read_only=True,
                    data_only=True,
                )
                worksheet = workbook.active

                rows = worksheet.iter_rows(values_only=True)
                headers = next(rows, None)
                if not headers:
                    raise ValueError("Excel file has no header row")

                header_names = [_normalise_header(h) for h in headers]

                print("Workbook sheets:", workbook.sheetnames)
                print("Using worksheet:", worksheet.title)
                print("Header names:", header_names)

                for row_number, values in enumerate(rows, start=2):
                    if max_rows and total_source_rows >= max_rows:
                        break

                    row = {
                        header_names[i]: values[i] if i < len(values) else None
                        for i in range(len(header_names))
                    }

                    total_source_rows += 1

                    product_level = _pick(
                        row,
                        "PRESENTATION / PACK LEVEL",
                        "PRODUCT LEVEL",
                        "PRODUCT_LEVEL",
                    ).upper()

                    dmd_entity_type = _pick(
                        row,
                        "VMP / VMPP/ AMP / AMPP",
                    ).upper()

                    bnf_code = _pick(
                        row,
                        "BNF CODE",
                        "BNF_CODE",
                        "BNF PRESENTATION CODE",
                    )

                    snomed_code = _pick(
                        row,
                        "SNOMED CODE",
                        "SNOMED_CODE",
                    )

                    bnf_description = _pick(
                        row,
                        "BNF NAME",
                        "BNF DESCRIPTION",
                        "BNF_DESCRIPTION",
                        "BNF PRESENTATION NAME",
                    )

                    if total_source_rows <= 5:
                        print(
                            {
                                "row_number": row_number,
                                "product_level": product_level,
                                "dmd_entity_type": dmd_entity_type,
                                "bnf_code": bnf_code,
                                "snomed_code": snomed_code,
                                "bnf_description": bnf_description,
                            }
                        )

                    rows_to_create.append(
                        BnfSnomedMappingStagingRow(
                            import_batch=batch,
                            bnf_code=bnf_code,
                            snomed_code=snomed_code,
                            product_level=product_level,
                            dmd_entity_type=dmd_entity_type,
                            vmp_id="",
                            amp_id="",
                            vmpp_id="",
                            ampp_id="",
                            bnf_description=bnf_description,
                            source_row_number=row_number,
                        )
                    )

                    if total_source_rows % flush_every_rows == 0:
                        written = _flush_stage_rows(rows_to_create)
                        total_rows_written += written
                        logger.warning(
                            "BNF/SNOMED batch %s processed %s source rows, flushed %s staging rows",
                            batch.id,
                            total_source_rows,
                            written,
                        )
                        batch.imported_rows = total_rows_written
                        batch.save(update_fields=["imported_rows", "updated_at"])
                        rows_to_create.clear()

        if rows_to_create:
            written = _flush_stage_rows(rows_to_create)
            total_rows_written += written
            rows_to_create.clear()

        batch.imported_rows = total_rows_written
        batch.status = "staged"
        batch.save(update_fields=["imported_rows", "status", "updated_at"])

        return {
            "batch_id": batch.id,
            "source_month": str(batch.source_month) if batch.source_month else "",
            "source_filename": batch.source_filename,
            "total_source_rows": total_source_rows,
            "staged_rows": total_rows_written,
            "status": batch.status,
        }

    except Exception as exc:
        batch.status = "failed"
        batch.notes = str(exc)
        batch.save(update_fields=["status", "notes", "updated_at"])
        raise