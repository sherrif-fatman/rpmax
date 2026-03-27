from django.core.management.base import BaseCommand, CommandError

from nhs_odp.models import OdpContractorImportBatch
from nhs_odp.services.contractors import promote_contractor_batch


class Command(BaseCommand):
    help = "Promote a staged contractor import batch into normalized contractor tables"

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
            batch = OdpContractorImportBatch.objects.get(id=batch_id)
        except OdpContractorImportBatch.DoesNotExist as exc:
            raise CommandError(f"Batch not found: {batch_id}") from exc

        result = promote_contractor_batch(batch)

        self.stdout.write(self.style.SUCCESS("Contractor promotion complete"))
        for key, value in result.items():
            self.stdout.write(f"{key}: {value}")