from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from nhs_odp.models import (
    BnfSnomedMapping,
    BnfSnomedMappingImportBatch,
    BnfSnomedMappingStagingRow,
)


class Command(BaseCommand):
    help = "Promote a staged BNF/SNOMED mapping batch into the live mapping table"

    def add_arguments(self, parser):
        parser.add_argument(
            "--batch-id",
            type=int,
            required=True,
            help="Import batch ID to promote",
        )

    def handle(self, *args, **options):
        batch_id = options["batch_id"]

        try:
            batch = BnfSnomedMappingImportBatch.objects.get(id=batch_id)
        except BnfSnomedMappingImportBatch.DoesNotExist as exc:
            raise CommandError(f"Batch not found: {batch_id}") from exc

        staged_qs = BnfSnomedMappingStagingRow.objects.filter(import_batch=batch)

        staged_count = staged_qs.count()
        if staged_count == 0:
            raise CommandError(f"No staging rows found for batch {batch_id}")

        with transaction.atomic():
            deleted_count, _ = BnfSnomedMapping.objects.all().delete()

            objects = [
                BnfSnomedMapping(
                    bnf_code=row.bnf_code,
                    snomed_code=row.snomed_code,
                    product_level=row.product_level,
                    dmd_entity_type=row.dmd_entity_type,
                    vmp_id=row.vmp_id,
                    amp_id=row.amp_id,
                    vmpp_id=row.vmpp_id,
                    ampp_id=row.ampp_id,
                    bnf_description=row.bnf_description,
                    latest_import_batch=batch,
                )
                for row in staged_qs.iterator(chunk_size=5000)
            ]

            BnfSnomedMapping.objects.bulk_create(objects, batch_size=5000)

            batch.promoted_rows = staged_count
            batch.status = "promoted"
            batch.save(update_fields=["promoted_rows", "status", "updated_at"])

        self.stdout.write(self.style.SUCCESS("BNF/SNOMED mapping promotion complete"))
        self.stdout.write(f"batch_id: {batch.id}")
        self.stdout.write(f"deleted_existing_rows: {deleted_count}")
        self.stdout.write(f"inserted_rows: {staged_count}")