import csv
import logging
import re
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Dict, Optional

from django.utils import timezone

from nhs_odp.models import OdpEpdImportBatch, OdpEpdStagingRow, OdpResource
from nhs_odp.services.files import download_file


logger = logging.getLogger(__name__)


def _clean(value) -> str:
    if value is None:
        return ""
    return str(value).strip().strip('"')

def _clean_year_month(value) -> str:
    cleaned = _clean(value)
    digits = re.sub(r"\D", "", cleaned)
    return digits[:6]

def _normalise_row_keys(row: Dict) -> Dict:
    return {_clean(k): v for k, v in row.items()}


def _extract_snapshot_month(resource_name: str, filename: str) -> date | None:
    text = f"{resource_name} {filename}"
    match = re.search(r"(20\d{2})(\d{2})", text)
    if not match:
        return None

    year = int(match.group(1))
    month = int(match.group(2))

    try:
        return date(year, month, 1)
    except ValueError:
        return None


def _to_decimal(value) -> Optional[Decimal]:
    cleaned = _clean(value)
    if cleaned == "":
        return None
    try:
        return Decimal(cleaned)
    except (InvalidOperation, TypeError, ValueError):
        return None


def _map_row(row: Dict) -> Dict:
    row = _normalise_row_keys(row)
    raw_row = {str(k): _clean(v) for k, v in row.items()}

    return {
        "year_month": _clean_year_month(row.get("YEAR_MONTH")),
        "regional_office_code": _clean(row.get("REGIONAL_OFFICE_CODE")),
        "icb_code": _clean(row.get("ICB_CODE")),
        "pco_code": _clean(row.get("PCO_CODE")),
        "practice_code": _clean(row.get("PRACTICE_CODE")),
        "postcode": _clean(row.get("POSTCODE")),
        "bnf_presentation_code": _clean(row.get("BNF_PRESENTATION_CODE")),
        "bnf_presentation_name": _clean(row.get("BNF_PRESENTATION_NAME")),
        "snomed_code": _clean(row.get("SNOMED_CODE")),
        "quantity": _to_decimal(row.get("QUANTITY")),
        "items": _to_decimal(row.get("ITEMS")),
        "total_quantity": _to_decimal(row.get("TOTAL_QUANTITY")),
        "nic": _to_decimal(row.get("NIC")),
        "actual_cost": _to_decimal(row.get("ACTUAL_COST")),
        "raw_row": raw_row,
    }


def stage_epd_resource(resource: OdpResource, batch_label: Optional[str] = None, max_rows: Optional[int] = None) -> Dict:
    if not resource.url:
        raise ValueError("Resource has no URL")

    filepath = download_file(resource.url)
    snapshot_month = _extract_snapshot_month(resource.name or "", filepath.name)

    batch = OdpEpdImportBatch.objects.create(
        dataset=resource.dataset,
        resource=resource,
        batch_label=batch_label or resource.name or f"epd-{timezone.now().isoformat()}",
        snapshot_month=snapshot_month,
        source_filename=filepath.name,
        source_url=resource.url,
        started_at=timezone.now(),
        status=OdpEpdImportBatch.STATUS_PENDING,
        raw_metadata={"local_file": str(filepath)},
    )

    required_fields = [
        "YEAR_MONTH",
        "ICB_CODE",
        "PCO_CODE",
        "PRACTICE_CODE",
        "POSTCODE",
        "BNF_PRESENTATION_CODE",
        "SNOMED_CODE",
    ]

    try:
        total_rows = 0
        staged_rows = 0
        valid_rows = 0
        invalid_rows = 0
        staging_objects = []

        with open(filepath, "r", encoding="utf-8-sig", newline="") as handle:
            reader = csv.DictReader(handle)

            for row_number, row in enumerate(reader, start=1):
                if max_rows and row_number > max_rows:
                     break

                row = _normalise_row_keys(row)
                mapped = _map_row(row)
                errors = []

            for field in required_fields:
                if _clean(row.get(field)) == "":
                    errors.append(f"Missing {field.lower()}")

                if mapped["items"] is None:
                    errors.append("Invalid items")

                if mapped["actual_cost"] is None:
                    errors.append("Invalid actual_cost")

                row_status = (
                    OdpEpdStagingRow.STATUS_VALID
                    if not errors
                    else OdpEpdStagingRow.STATUS_INVALID
                )

                staging_objects.append(
                    OdpEpdStagingRow(
                        import_batch=batch,
                        row_number=row_number,
                        year_month=mapped["year_month"],
                        regional_office_code=mapped["regional_office_code"],
                        icb_code=mapped["icb_code"],
                        pco_code=mapped["pco_code"],
                        practice_code=mapped["practice_code"],
                        postcode=mapped["postcode"],
                        bnf_presentation_code=mapped["bnf_presentation_code"],
                        bnf_presentation_name=mapped["bnf_presentation_name"],
                        snomed_code=mapped["snomed_code"],
                        quantity=mapped["quantity"],
                        items=mapped["items"],
                        total_quantity=mapped["total_quantity"],
                        nic=mapped["nic"],
                        actual_cost=mapped["actual_cost"],
                        status=row_status,
                        validation_errors=errors,
                        raw_row=mapped["raw_row"],
                    )
                )

                staged_rows += 1
                if errors:
                    invalid_rows += 1
                else:
                    valid_rows += 1

                if len(staging_objects) >= 5000:
                    OdpEpdStagingRow.objects.bulk_create(staging_objects, batch_size=1000)
                    staging_objects = []

        if staging_objects:
            OdpEpdStagingRow.objects.bulk_create(staging_objects, batch_size=1000)

        batch.total_rows = total_rows
        batch.staged_rows = staged_rows
        batch.valid_rows = valid_rows
        batch.invalid_rows = invalid_rows
        batch.status = OdpEpdImportBatch.STATUS_STAGED
        batch.completed_at = timezone.now()
        batch.save(
            update_fields=[
                "total_rows",
                "staged_rows",
                "valid_rows",
                "invalid_rows",
                "status",
                "completed_at",
                "updated_at",
            ]
        )

        return {
            "batch_id": batch.id,
            "resource_id": resource.id,
            "resource_name": resource.name,
            "snapshot_month": str(batch.snapshot_month) if batch.snapshot_month else "",
            "rows": total_rows,
            "staged_rows": staged_rows,
            "valid_rows": valid_rows,
            "invalid_rows": invalid_rows,
            "file": str(filepath),
        }

    except Exception as exc:
        batch.status = OdpEpdImportBatch.STATUS_FAILED
        batch.notes = str(exc)
        batch.completed_at = timezone.now()
        batch.save(update_fields=["status", "notes", "completed_at", "updated_at"])
        raise