#Stages data ingestion to staging tables them promotes to maindb.py

import logging
from pathlib import Path
from typing import Dict, Iterable, Optional

import pandas as pd
from django.db import transaction
from django.utils import timezone
import re
from datetime import date

from nhs_odp.models import (
    OdpContractor,
    OdpContractorImportBatch,
    OdpContractorStagingRow,
    OdpContractorType,
    OdpIntegratedCareBoard,
    OdpRegion,
    OdpResource,
)
from nhs_odp.services.files import download_file


logger = logging.getLogger(__name__)


def _clean(value):
    if value is None:
        return ""
    if pd.isna(value):
        return ""
    return str(value).strip()


def _bool_from_status(status: str) -> bool:
    status_l = (status or "").strip().lower()
    if status_l in {"active", "open", "current", "yes", "y", "true"}:
        return True
    if status_l in {"inactive", "closed", "ceased", "no", "n", "false"}:
        return False
    return True



def _extract_snapshot_month(resource_name: str, filename: str) -> date | None:
    """
    Extract YYYYMM from resource name or filename and convert to date(YYYY, MM, 1)
    """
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


def _find_column(row: Dict, candidates: Iterable[str]) -> str:
    lowered = {str(k).strip().lower(): k for k in row.keys()}
    for candidate in candidates:
        key = lowered.get(candidate.lower())
        if key:
            return key
    return ""


def _map_row(row: Dict) -> Dict:
    ods_key = _find_column(row, [
        "CONTRACTOR_CODE",
        "ODS CODE", "ODS_CODE", "CONTRACTOR CODE", "CODE", "ORGANISATION CODE"
    ])
    name_key = _find_column(row, [
        "CONTRACTOR_NAME",
        "TRADING_NAME",
        "NAME", "CONTRACTOR NAME", "ORGANISATION NAME"
    ])
    trading_name_key = _find_column(row, [
        "TRADING_NAME",
    ])
    contractor_type_key = _find_column(row, [
        "CONTRACTOR_TYPE",
        "PHARMACY_TYPE",
        "CONTRACTOR TYPE", "TYPE", "ORGANISATION TYPE"
    ])
    status_key = _find_column(row, [
        "STATUS", "CONTRACTOR STATUS", "ORGANISATION STATUS"
    ])

    addr1_key = _find_column(row, [
        "ADDRESS_FIELD1",
        "ADDRESS LINE 1", "ADDRESS1", "ADDRESS_1"
    ])
    addr2_key = _find_column(row, [
        "ADDRESS_FIELD2",
        "ADDRESS LINE 2", "ADDRESS2", "ADDRESS_2"
    ])
    addr3_key = _find_column(row, [
        "ADDRESS_FIELD3",
        "ADDRESS LINE 3", "ADDRESS3", "ADDRESS_3"
    ])
    addr4_key = _find_column(row, [
        "ADDRESS_FIELD4",
    ])

    city_key = _find_column(row, [
        "CITY", "TOWN", "LOCALITY"
    ])
    county_key = _find_column(row, [
        "COUNTY"
    ])
    postcode_key = _find_column(row, [
        "POST_CODE",
        "POSTCODE", "POST CODE"
    ])
    phone_key = _find_column(row, [
        "PHONE_NUMBER",
        "PHONE", "TELEPHONE", "TELEPHONE NUMBER"
    ])
    email_key = _find_column(row, [
        "EMAIL", "EMAIL ADDRESS"
    ])
    prescribing_group_key = _find_column(row, [
        "DISPENSER_ACCOUNT_TYPE",
        "PRESCRIBING GROUP", "PRIMARY CARE ORGANISATION", "COMMISSIONER"
    ])
    region_key = _find_column(row, [
        "REGION_NAME",
        "REGION", "NHS REGION"
    ])
    icb_key = _find_column(row, [
        "ICB_NAME",
        "ICB", "INTEGRATED CARE BOARD"
    ])

    status = _clean(row.get(status_key)) if status_key else ""

    raw_row = {}
    for k, v in row.items():
        if pd.isna(v):
            raw_row[str(k)] = ""
        else:
            raw_row[str(k)] = v

    address_3 = _clean(row.get(addr3_key)) if addr3_key else ""
    address_4 = _clean(row.get(addr4_key)) if addr4_key else ""

    # fold ADDRESS_FIELD4 into line 3 if present
    if address_3 and address_4:
        merged_address_3 = f"{address_3}, {address_4}"
    else:
        merged_address_3 = address_3 or address_4

    contractor_type = _clean(row.get(contractor_type_key)) if contractor_type_key else ""

    return {
        "ods_code": _clean(row.get(ods_key)) if ods_key else "",
        "name": _clean(row.get(name_key)) if name_key else "",
        "contractor_type_name": contractor_type,
        "status_text": status,
        "address_line_1": _clean(row.get(addr1_key)) if addr1_key else "",
        "address_line_2": _clean(row.get(addr2_key)) if addr2_key else "",
        "address_line_3": merged_address_3,
        "city": _clean(row.get(city_key)) if city_key else "",
        "county": _clean(row.get(county_key)) if county_key else "",
        "postcode": _clean(row.get(postcode_key)) if postcode_key else "",
        "phone": _clean(row.get(phone_key)) if phone_key else "",
        "email": _clean(row.get(email_key)) if email_key else "",
        "prescribing_group": _clean(row.get(prescribing_group_key)) if prescribing_group_key else "",
        "region_name": _clean(row.get(region_key)) if region_key else "",
        "icb_name": _clean(row.get(icb_key)) if icb_key else "",
        "is_active": True,
        "raw_row": raw_row,
    }


def _read_dataframe(filepath: Path) -> pd.DataFrame:
    suffix = filepath.suffix.lower()
    if suffix == ".csv":
        return pd.read_csv(filepath).fillna("")
    if suffix in {".xls", ".xlsx"}:
        return pd.read_excel(filepath).fillna("")
    raise ValueError(f"Unsupported file type: {suffix}")


def stage_contractor_details(resource: OdpResource, batch_label: Optional[str] = None) -> Dict:
    if not resource.url:
        raise ValueError("Resource has no URL")

    filepath = download_file(resource.url)
    
    snapshot_month = _extract_snapshot_month(resource.name or "", filepath.name)

    batch = OdpContractorImportBatch.objects.create(
        dataset=resource.dataset,
        resource=resource,
        batch_label=batch_label or resource.name or f"contractor-details-{timezone.now().isoformat()}",
        source_filename=filepath.name,
        source_url=resource.url,
        snapshot_month=snapshot_month,
        started_at=timezone.now(),
        status=OdpContractorImportBatch.STATUS_PENDING,
        raw_metadata={"local_file": str(filepath)},
    )

    try:
        df = _read_dataframe(filepath)
        records = df.to_dict(orient="records")

        staged_rows = 0
        valid_rows = 0
        invalid_rows = 0

        staging_objects = []

        for index, row in enumerate(records, start=1):
            mapped = _map_row(row)
            errors = []

            if not mapped["ods_code"]:
                errors.append("Missing ods_code")

            row_status = (
                OdpContractorStagingRow.STATUS_VALID
                if not errors
                else OdpContractorStagingRow.STATUS_INVALID
            )

            staging_objects.append(
                OdpContractorStagingRow(
                    import_batch=batch,
                    row_number=index,
                    ods_code=mapped["ods_code"],
                    name=mapped["name"],
                    contractor_type_name=mapped["contractor_type_name"],
                    status_text=mapped["status_text"],
                    address_line_1=mapped["address_line_1"],
                    address_line_2=mapped["address_line_2"],
                    address_line_3=mapped["address_line_3"],
                    city=mapped["city"],
                    county=mapped["county"],
                    postcode=mapped["postcode"],
                    phone=mapped["phone"],
                    email=mapped["email"],
                    region_name=mapped["region_name"],
                    icb_name=mapped["icb_name"],
                    prescribing_group=mapped["prescribing_group"],
                    is_active=mapped["is_active"],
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

        OdpContractorStagingRow.objects.bulk_create(staging_objects, batch_size=1000)

        batch.total_rows = len(records)
        batch.staged_rows = staged_rows
        batch.valid_rows = valid_rows
        batch.invalid_rows = invalid_rows
        batch.status = OdpContractorImportBatch.STATUS_STAGED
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
            "rows": len(records),
            "staged_rows": staged_rows,
            "valid_rows": valid_rows,
            "invalid_rows": invalid_rows,
            "file": str(filepath),
        }

    except Exception as exc:
        batch.status = OdpContractorImportBatch.STATUS_FAILED
        batch.notes = str(exc)
        batch.completed_at = timezone.now()
        batch.save(update_fields=["status", "notes", "completed_at", "updated_at"])
        raise


@transaction.atomic
def promote_contractor_batch(batch: OdpContractorImportBatch) -> Dict:
    created = 0
    updated = 0
    skipped = 0
    promoted = 0

    valid_rows = batch.staging_rows.filter(status=OdpContractorStagingRow.STATUS_VALID).order_by("row_number")

    for row in valid_rows:
        contractor_type = None
        region = None
        icb = None

        if row.contractor_type_name:
            contractor_type, _ = OdpContractorType.objects.get_or_create(name=row.contractor_type_name)

        if row.region_name:
            region, _ = OdpRegion.objects.get_or_create(name=row.region_name)

        if row.icb_name:
            icb, _ = OdpIntegratedCareBoard.objects.get_or_create(name=row.icb_name)

        contractor, was_created = OdpContractor.objects.update_or_create(
            ods_code=row.ods_code,
            defaults={
                "name": row.name,
                "status_text": row.status_text,
                "contractor_type": contractor_type,
                "region": region,
                "icb": icb,
                "address_line_1": row.address_line_1,
                "address_line_2": row.address_line_2,
                "address_line_3": row.address_line_3,
                "city": row.city,
                "county": row.county,
                "postcode": row.postcode,
                "phone": row.phone,
                "email": row.email,
                "prescribing_group": row.prescribing_group,
                "is_active": row.is_active,
                "source_dataset": batch.dataset,
                "source_resource": batch.resource,
                "latest_import_batch": batch,
                "raw_row": row.raw_row,
            },
        )

        row.status = OdpContractorStagingRow.STATUS_PROMOTED
        row.promoted_at = timezone.now()
        row.save(update_fields=["status", "promoted_at", "updated_at"])

        promoted += 1
        if was_created:
            created += 1
        else:
            updated += 1

    skipped = batch.invalid_rows

    batch.promoted_rows = promoted
    batch.created_rows = created
    batch.updated_rows = updated
    batch.skipped_rows = skipped
    batch.status = OdpContractorImportBatch.STATUS_PROMOTED
    batch.completed_at = timezone.now()
    batch.save(
        update_fields=[
            "promoted_rows",
            "created_rows",
            "updated_rows",
            "skipped_rows",
            "status",
            "completed_at",
            "updated_at",
        ]
    )

    return {
        "batch_id": batch.id,
        "valid_rows": batch.valid_rows,
        "invalid_rows": batch.invalid_rows,
        "promoted_rows": promoted,
        "created_rows": created,
        "updated_rows": updated,
        "skipped_rows": skipped,
    }