import logging

from django.db import transaction

from nhs_odp.models import (
    OdpEpdAggregateImportBatch,
    OdpEpdAggregateStagingRow,
    OdpEpdFact,
)

logger = logging.getLogger(__name__)


def _chunked_queryset(queryset, chunk_size=50000):
    start = 0
    while True:
        batch = list(queryset[start:start + chunk_size])
        if not batch:
            break
        yield batch
        start += chunk_size


def promote_epd_aggregate_batch(batch: OdpEpdAggregateImportBatch, chunk_size: int = 50000) -> dict:
    if not batch.snapshot_month:
        raise ValueError("Batch has no snapshot_month")

    staging_qs = OdpEpdAggregateStagingRow.objects.filter(import_batch=batch).order_by("id")
    staging_count = staging_qs.count()

    if staging_count == 0:
        raise ValueError("No aggregate staging rows found for this batch")

    # Replace snapshot strategy: delete the month and reload it
    deleted_count, _ = OdpEpdFact.objects.filter(snapshot_month=batch.snapshot_month).delete()

    inserted = 0

    for chunk_number, staging_chunk in enumerate(_chunked_queryset(staging_qs, chunk_size=chunk_size), start=1):
        fact_objects = [
            OdpEpdFact(
                snapshot_month=batch.snapshot_month,
                year_month=row.year_month,
                icb_code=row.icb_code,
                postcode=row.postcode,
                bnf_presentation_code=row.bnf_presentation_code,
                bnf_presentation_name=row.bnf_presentation_name,
                snomed_code=row.snomed_code,
                items=row.items,
                quantity=row.quantity,
                total_quantity=row.total_quantity,
                nic=row.nic,
                actual_cost=row.actual_cost,
                source_row_count=row.source_row_count,
                source_dataset=batch.dataset,
                source_resource=batch.resource,
                latest_import_batch=batch,
            )
            for row in staging_chunk
        ]

        with transaction.atomic():
            OdpEpdFact.objects.bulk_create(fact_objects, batch_size=5000)

        inserted += len(fact_objects)

        logger.warning(
            "EPD promote batch %s inserted %s/%s rows (chunk %s)",
            batch.id,
            inserted,
            staging_count,
            chunk_number,
        )

    return {
        "batch_id": batch.id,
        "snapshot_month": str(batch.snapshot_month),
        "staging_rows": staging_count,
        "deleted_existing_rows": deleted_count,
        "inserted_rows": inserted,
    }