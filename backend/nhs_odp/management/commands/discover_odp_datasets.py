#Mirrors ODP structure to using meta data to describe what datasets are available for use

from django.core.management.base import BaseCommand, CommandError

from nhs_odp.services.discovery import sync_dataset_metadata


class Command(BaseCommand):
    help = "Discover and sync dataset/resource metadata from NHS ODP"

    def add_arguments(self, parser):
        parser.add_argument(
            "--dataset",
            type=str,
            help="Optional specific dataset name to sync",
        )

    def handle(self, *args, **options):
        dataset_name = options.get("dataset")

        try:
            processed = sync_dataset_metadata(dataset_name=dataset_name)
        except Exception as exc:
            raise CommandError(f"NHS ODP discovery failed: {exc}") from exc

        if dataset_name:
            self.stdout.write(
                self.style.SUCCESS(f"Successfully synced dataset '{dataset_name}'")
            )
        else:
            self.stdout.write(
                self.style.SUCCESS(f"Successfully synced {processed} NHS ODP datasets")
            )