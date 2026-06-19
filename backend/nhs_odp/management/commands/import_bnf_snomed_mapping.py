from django.core.management.base import BaseCommand

from nhs_odp.services.bnf_snomed_stream import stage_bnf_snomed_mapping_from_url


class Command(BaseCommand):
    help = "Import NHSBSA BNF/SNOMED mapping ZIP into staging"

    def add_arguments(self, parser):
        parser.add_argument(
            "--source-url",
            type=str,
            required=True,
            help="Direct NHSBSA ZIP URL",
        )
        parser.add_argument(
            "--batch-label",
            type=str,
            help="Optional batch label",
        )
        parser.add_argument(
            "--max-rows",
            type=int,
            help="Optional row limit for testing",
        )
        parser.add_argument(
            "--flush-every-rows",
            type=int,
            default=5000,
            help="Flush staging rows every N source rows",
        )

    def handle(self, *args, **options):
        result = stage_bnf_snomed_mapping_from_url(
            source_url=options["source_url"],
            batch_label=options.get("batch_label"),
            max_rows=options.get("max_rows"),
            flush_every_rows=options.get("flush_every_rows"),
        )

        self.stdout.write(self.style.SUCCESS("BNF/SNOMED mapping staging complete"))
        for key, value in result.items():
            self.stdout.write(f"{key}: {value}")