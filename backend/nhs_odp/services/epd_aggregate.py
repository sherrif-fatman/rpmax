import csv
import logging
import re
from collections import defaultdict
from datetime import date
from decimal import Decimal, InvalidOperation
from typing import Dict, Optional, Tuple

from django.utils import timezone

from nhs_odp.models import (
    OdpEpdAggregateImportBatch,
    OdpEpdAggregateStagingRow,
    OdpResource,
)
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


def _to_decimal(value) -> Decimal:
    cleaned = _clean(value)
    if cleaned == "":
        return Decimal("0")
    try:
        return Decimal(cleaned)
    except (InvalidOperation, TypeError, ValueError):
        return Decimal("0")


def _normalise_row_keys(row: Dict) -> Dict:
    return {_clean(k): v for k, v in row.items()}


def stage_epd_resource_aggregated(
    resource: OdpResource,
    batch_label: Optional[str] = None,
    max_rows: Optional[int] = None,
) -> Dict:
    if not resource.url:
        raise ValueError("Resource has no URL")

    filepath = download_file(resource.url)
    snapshot_month = _extract_snapshot_month(resource.name or "", filepath.name)

    batch = OdpEpdAggregateImportBatch.objects.create(
        dataset=resource.dataset,
        resource=resource,
        batch_label=batch_label or resource.name or f"epd-aggregate-{timezone.now().isoformat()}",
        snapshot_month=snapshot_month,
        source_filename=filepath.name,
        source_url=resource.url,
        started_at=timezone.now(),
        status=OdpEpdAggregateImportBatch.STATUS_PENDING,
        raw_metadata={"local_file": str(filepath)},
    )

    aggregates: defaultdict[Tuple[str, str, str, str, str, str], Dict[str, Decimal | int]] = defaultdict(
        lambda: {
            "items": Decimal("0"),
            "quantity": Decimal("0"),
            "total_quantity": Decimal("0"),
            "nic": Decimal("0"),
            "actual_cost": Decimal("0"),
            "source_row_count": 0,
        }
    )

    try:
        total_source_rows = 0

        with open(filepath, "r", encoding="utf-8-sig", newline="") as handle:
            reader = csv.DictReader(handle)

            for row_number, row in enumerate(reader, start=1):
                if max_rows and row_number > max_rows:
                    break

                row = _normalise_row_keys(row)
                total_source_rows += 1

                year_month = _clean_year_month(row.get("YEAR_MONTH"))
                icb_code = _clean(row.get("ICB_CODE"))
                pco_code = _clean(row.get("PCO_CODE"))
                postcode = _clean(row.get("POSTCODE"))
                bnf_presentation_code = _clean(row.get("BNF_PRESENTATION_CODE"))
                snomed_code = _clean(row.get("SNOMED_CODE"))

                if not year_month or not bnf_presentation_code:
                    continue

                key = (
                    year_month,
                    icb_code,
                    pco_code,
                    postcode,
                    bnf_presentation_code,
                    snomed_code,
                )

                agg = aggregates[key]
                agg["items"] += _to_decimal(row.get("ITEMS"))
                agg["quantity"] += _to_decimal(row.get("QUANTITY"))
                agg["total_quantity"] += _to_decimal(row.get("TOTAL_QUANTITY"))
                agg["nic"] += _to_decimal(row.get("NIC"))
                agg["actual_cost"] += _to_decimal(row.get("ACTUAL_COST"))
                agg["source_row_count"] += 1

        staging_objects = []
        for (
            year_month,
            icb_code,
            pco_code,
            postcode,
            bnf_presentation_code,
            snomed_code,
        ), values in aggregates.items():
            staging_objects.append(
                OdpEpdAggregateStagingRow(
                    import_batch=batch,
                    year_month=year_month,
                    icb_code=icb_code,
                    pco_code=pco_code,
                    postcode=postcode,
                    bnf_presentation_code=bnf_presentation_code,
                    snomed_code=snomed_code,
                    items=values["items"],
                    quantity=values["quantity"],
                    total_quantity=values["total_quantity"],
                    nic=values["nic"],
                    actual_cost=values["actual_cost"],
                    source_row_count=values["source_row_count"],
                )
            )

        OdpEpdAggregateStagingRow.objects.bulk_create(staging_objects, batch_size=2000)

        batch.total_source_rows = total_source_rows
        batch.aggregated_rows = len(staging_objects)
        batch.status = OdpEpdAggregateImportBatch.STATUS_STAGED
        batch.completed_at = timezone.now()
        batch.save(
            update_fields=[
                "total_source_rows",
                "aggregated_rows",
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
            "total_source_rows": total_source_rows,
            "aggregated_rows": len(staging_objects),
            "file": str(filepath),
        }

    except Exception as exc:
        batch.status = OdpEpdAggregateImportBatch.STATUS_FAILED
        batch.notes = str(exc)
        batch.completed_at = timezone.now()
        batch.save(update_fields=["status", "notes", "completed_at", "updated_at"])
        raise