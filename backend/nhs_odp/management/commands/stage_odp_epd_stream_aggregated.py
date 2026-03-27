from django.core.management.base import BaseCommand, CommandError

from nhs_odp.models import OdpDataset, OdpResource
from nhs_odp.services.epd_stream import stage_epd_resource_stream_aggregated


class Command(BaseCommand):
    help = "Stream and aggregate EPD rows from an NHS ODP CSV resource"

    def add_arguments(self, parser):
        parser.add_argument(
            "--dataset",
            type=str,
            default="english-prescribing-dataset-epd-with-snomed-code",
            help="Dataset slug/name.",
        )
        parser.add_argument(
            "--resource-id",
            type=int,
            help="Local OdpResource ID to stage from",
        )
        parser.add_argument(
            "--list-resources",
            action="store_true",
            help="List available resources for the dataset and exit",
        )
        parser.add_argument(
            "--batch-label",
            type=str,
            help="Optional batch label",
        )
        parser.add_argument(
            "--max-rows",
            type=int,
            help="Optional row limit for test staging",
        )
        parser.add_argument(
            "--flush-every-rows",
            type=int,
            default=50000,
            help="Flush aggregate rows every N source rows",
        )

    def handle(self, *args, **options):
        dataset_name = options["dataset"]
        resource_id = options.get("resource_id")
        list_resources = options.get("list_resources", False)
        batch_label = options.get("batch_label")
        max_rows = options.get("max_rows")
        flush_every_rows = options.get("flush_every_rows")

        try:
            dataset = OdpDataset.objects.prefetch_related("resources").get(name=dataset_name)
        except OdpDataset.DoesNotExist as exc:
            raise CommandError(f"Dataset not found: {dataset_name}") from exc

        if list_resources:
            self.stdout.write(self.style.SUCCESS(f"Resources for {dataset.title}"))
            for resource in dataset.resources.all().order_by("position", "id"):
                self.stdout.write(
                    f"[id={resource.id}] {resource.name} | format={resource.format} | datastore={resource.datastore_active} | url={resource.url}"
                )
            return

        if resource_id:
            try:
                resource = dataset.resources.get(id=resource_id)
            except OdpResource.DoesNotExist as exc:
                raise CommandError(f"Resource {resource_id} does not belong to dataset {dataset_name}") from exc
        else:
            resource = dataset.resources.order_by("-position", "-id").first()
            if not resource:
                raise CommandError("No resource found for dataset")

        result = stage_epd_resource_stream_aggregated(
            resource=resource,
            batch_label=batch_label,
            max_rows=max_rows,
            flush_every_rows=flush_every_rows,
        )

        self.stdout.write(self.style.SUCCESS("EPD stream aggregated staging complete"))
        for key, value in result.items():
            self.stdout.write(f"{key}: {value}")