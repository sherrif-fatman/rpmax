from django.core.management.base import BaseCommand, CommandError
from django.db.models import Sum

from nhs_odp.models import OdpEpdFact


class Command(BaseCommand):
    help = "Report top EPD products by postcode or ICB for a given snapshot month"

    ALLOWED_METRICS = {
        "actual_cost": "actual_cost",
        "items": "items",
        "quantity": "quantity",
        "total_quantity": "total_quantity",
        "nic": "nic",
    }

    def add_arguments(self, parser):
        parser.add_argument(
            "--snapshot-month",
            type=str,
            required=True,
            help="Snapshot month in YYYY-MM-DD format, e.g. 2026-01-01",
        )
        parser.add_argument(
            "--postcode",
            type=str,
            help='Filter by postcode, e.g. "B43 6EE"',
        )
        parser.add_argument(
            "--icb-code",
            type=str,
            help='Filter by ICB code, e.g. "QUA"',
        )
        parser.add_argument(
            "--metric",
            type=str,
            default="actual_cost",
            choices=self.ALLOWED_METRICS.keys(),
            help="Metric to rank by",
        )
        parser.add_argument(
            "--limit",
            type=int,
            default=20,
            help="Number of rows to return",
        )

    def handle(self, *args, **options):
        snapshot_month = options["snapshot_month"]
        postcode = options.get("postcode")
        icb_code = options.get("icb_code")
        metric = options["metric"]
        limit = options["limit"]

        if not postcode and not icb_code:
            raise CommandError("Provide either --postcode or --icb-code")

        qs = OdpEpdFact.objects.filter(snapshot_month=snapshot_month)

        if postcode:
            qs = qs.filter(postcode__iexact=postcode.strip())

        if icb_code:
            qs = qs.filter(icb_code__iexact=icb_code.strip())

        if not qs.exists():
            self.stdout.write(self.style.WARNING("No matching EPD facts found."))
            return

        metric_field = self.ALLOWED_METRICS[metric]

        grouped = (
            qs.values("bnf_presentation_code", "snomed_code")
            .annotate(
                sum_actual_cost=Sum("actual_cost"),
                sum_items=Sum("items"),
                sum_quantity=Sum("quantity"),
                sum_total_quantity=Sum("total_quantity"),
                sum_nic=Sum("nic"),
                sum_source_rows=Sum("source_row_count"),
            )
            .order_by(f"-sum_{metric_field}")[:limit]
        )

        scope_parts = [f"snapshot_month={snapshot_month}"]
        if postcode:
            scope_parts.append(f"postcode={postcode.strip()}")
        if icb_code:
            scope_parts.append(f"icb_code={icb_code.strip()}")

        self.stdout.write(self.style.SUCCESS("EPD top products report"))
        self.stdout.write(f"Scope: {', '.join(scope_parts)}")
        self.stdout.write(f"Ranked by: {metric}")
        self.stdout.write("")

        for idx, row in enumerate(grouped, start=1):
            self.stdout.write(
                f"{idx:>2}. "
                f"BNF={row['bnf_presentation_code']} | "
                f"SNOMED={row['snomed_code'] or '-'} | "
                f"actual_cost={row['sum_actual_cost']} | "
                f"items={row['sum_items']} | "
                f"quantity={row['sum_quantity']} | "
                f"total_quantity={row['sum_total_quantity']} | "
                f"nic={row['sum_nic']} | "
                f"source_rows={row['sum_source_rows']}"
            )