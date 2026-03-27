from django.core.management.base import BaseCommand, CommandError

from nhs_odp.models import OdpEpdAggregateImportBatch
from nhs_odp.services.epd_promote import promote_epd_aggregate_batch


class Command(BaseCommand):
    help = "Promote aggregated EPD staging rows into the final EPD fact table"

    def add_arguments(self, parser):
        parser.add_argument(
            "--batch-id",
            type=int,
            required=True,
            help="Aggregate import batch ID to promote",
        )
        parser.add_argument(
            "--chunk-size",
            type=int,
            default=50000,
            help="Number of staging rows to process per chunk",
        )

    def handle(self, *args, **options):
        batch_id = options["batch_id"]
        chunk_size = options["chunk_size"]

        try:
            batch = OdpEpdAggregateImportBatch.objects.get(id=batch_id)
        except OdpEpdAggregateImportBatch.DoesNotExist as exc:
            raise CommandError(f"Batch not found: {batch_id}") from exc

        result = promote_epd_aggregate_batch(batch=batch, chunk_size=chunk_size)

        self.stdout.write(self.style.SUCCESS("EPD aggregate promotion complete"))
        for key, value in result.items():
            self.stdout.write(f"{key}: {value}")