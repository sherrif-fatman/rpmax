# to inspect a dataset (replace name): docker compose exec backend python manage.py inspect_odp_dataset --name "contractor-details"
# Shows raw meta data keys: docker compose exec backend python manage.py inspect_odp_dataset --name english-prescribing-dataset-epd-with-snomed-code --show-raw

from django.core.management.base import BaseCommand, CommandError

from nhs_odp.models import OdpDataset


class Command(BaseCommand):
    help = "Inspect a single NHS ODP dataset and list its resources"

    def add_arguments(self, parser):
        parser.add_argument(
            "--name",
            type=str,
            help="Exact dataset slug/name, e.g. english-prescribing-dataset-epd",
        )
        parser.add_argument(
            "--id",
            type=int,
            help="Local database ID of the dataset",
        )
        parser.add_argument(
            "--show-raw",
            action="store_true",
            help="Show raw metadata keys stored for the dataset and resources",
        )

    def handle(self, *args, **options):
        dataset_name = options.get("name")
        dataset_id = options.get("id")
        show_raw = options.get("show_raw", False)

        if not dataset_name and not dataset_id:
            raise CommandError("Provide either --name or --id")

        if dataset_name and dataset_id:
            raise CommandError("Use either --name or --id, not both")

        try:
            if dataset_id:
                ds = OdpDataset.objects.prefetch_related("resources").get(id=dataset_id)
            else:
                ds = OdpDataset.objects.prefetch_related("resources").get(name=dataset_name)
        except OdpDataset.DoesNotExist as exc:
            raise CommandError("Dataset not found") from exc

        self.stdout.write("")
        self.stdout.write(self.style.SUCCESS("DATASET"))
        self.stdout.write(f"ID: {ds.id}")
        self.stdout.write(f"CKAN ID: {ds.ckan_id}")
        self.stdout.write(f"Name: {ds.name}")
        self.stdout.write(f"Title: {ds.title}")
        self.stdout.write(f"State: {ds.state or '-'}")
        self.stdout.write(f"Version: {ds.version or '-'}")
        self.stdout.write(f"Author: {ds.author or '-'}")
        self.stdout.write(f"Maintainer: {ds.maintainer or '-'}")
        self.stdout.write(f"License: {ds.license_title or '-'} ({ds.license_id or '-'})")
        self.stdout.write(f"Owner org: {ds.owner_org or '-'}")
        self.stdout.write(f"Source URL: {ds.source_url or '-'}")
        self.stdout.write(f"Metadata modified: {ds.metadata_modified or '-'}")
        self.stdout.write(f"Created at: {ds.created_at}")
        self.stdout.write(f"Updated at: {ds.updated_at}")
        self.stdout.write(f"Resource count: {ds.resources.count()}")
        self.stdout.write("")

        self.stdout.write(self.style.SUCCESS("NOTES"))
        notes = (ds.notes or "").strip()
        self.stdout.write(notes if notes else "-")
        self.stdout.write("")

        self.stdout.write(self.style.SUCCESS("RESOURCES"))
        resources = list(ds.resources.all().order_by("position", "id"))

        if not resources:
            self.stdout.write("No resources found.")
            self.stdout.write("")
            return

        for idx, resource in enumerate(resources, start=1):
            self.stdout.write(f"[{idx}] {resource.name or '-'}")
            self.stdout.write(f"    Local ID: {resource.id}")
            self.stdout.write(f"    CKAN ID: {resource.ckan_id}")
            self.stdout.write(f"    Format: {resource.format or '-'}")
            self.stdout.write(f"    Datastore active: {resource.datastore_active}")
            self.stdout.write(f"    Resource type: {resource.resource_type or '-'}")
            self.stdout.write(f"    Position: {resource.position}")
            self.stdout.write(f"    URL: {resource.url or '-'}")
            self.stdout.write(f"    Last modified: {resource.last_modified or '-'}")
            self.stdout.write(f"    Metadata modified: {resource.metadata_modified or '-'}")

            description = (resource.description or "").strip()
            if description:
                self.stdout.write("    Description:")
                for line in description.splitlines():
                    self.stdout.write(f"      {line}")

            if show_raw:
                dataset_keys = ", ".join(sorted(ds.raw_metadata.keys()))
                resource_keys = ", ".join(sorted(resource.raw_metadata.keys()))
                self.stdout.write(f"    Raw dataset keys: {dataset_keys}")
                self.stdout.write(f"    Raw resource keys: {resource_keys}")

            self.stdout.write("")