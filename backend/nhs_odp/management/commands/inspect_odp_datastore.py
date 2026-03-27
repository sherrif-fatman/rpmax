import json

from django.core.management.base import BaseCommand, CommandError

from nhs_odp.models import OdpResource
from nhs_odp.services.epd_datastore import (
    fetch_datastore_search_sample,
    fetch_epd_aggregated_sample,
    fetch_epd_distinct_year_months,
)


class Command(BaseCommand):
    help = "Inspect an NHS ODP datastore-backed resource"

    def add_arguments(self, parser):
        parser.add_argument(
            "--resource-id",
            type=int,
            required=True,
            help="Local OdpResource ID",
        )
        parser.add_argument(
            "--mode",
            type=str,
            default="sample",
            choices=["sample", "aggregate", "months"],
            help="Inspection mode",
        )
        parser.add_argument(
            "--limit",
            type=int,
            default=5,
            help="Limit rows returned",
        )

    def handle(self, *args, **options):
        resource_id = options["resource_id"]
        mode = options["mode"]
        limit = options["limit"]

        try:
            resource = OdpResource.objects.select_related("dataset").get(id=resource_id)
        except OdpResource.DoesNotExist as exc:
            raise CommandError(f"Resource not found: {resource_id}") from exc

        if mode == "sample":
            result = fetch_datastore_search_sample(resource, limit=limit)
        elif mode == "aggregate":
            result = fetch_epd_aggregated_sample(resource, limit=limit)
        elif mode == "months":
            result = fetch_epd_distinct_year_months(resource)
        else:
            raise CommandError(f"Unsupported mode: {mode}")

        self.stdout.write(self.style.SUCCESS(f"Dataset: {resource.dataset.title}"))
        self.stdout.write(f"Resource: {resource.name}")
        self.stdout.write(f"Local resource ID: {resource.id}")
        self.stdout.write(f"CKAN resource ID: {resource.ckan_id}")
        self.stdout.write("")

        records = result.get("records", [])
        fields = result.get("fields", [])

        self.stdout.write(f"Returned records: {len(records)}")
        if fields:
            self.stdout.write("Fields:")
            self.stdout.write(", ".join(field.get("id", "?") for field in fields))
            self.stdout.write("")

        for i, record in enumerate(records, start=1):
            self.stdout.write(f"[{i}]")
            self.stdout.write(json.dumps(record, indent=2, default=str))
            self.stdout.write("")