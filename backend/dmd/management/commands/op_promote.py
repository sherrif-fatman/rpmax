from typing import Dict, List

from django.core.management.base import BaseCommand
from django.db import transaction
from django.db.models import Count

from dmd.models.maindb import TariffItem, OpPrescribingMonthly
from dmd.models.staging import OpPrescribingMonthlyStaging


class Command(BaseCommand):
    help = "Validate staging run and upsert into OpPrescribingMonthly (main). Optionally clears staging."

    def add_arguments(self, parser):
        parser.add_argument("--run-id", required=True, help="Run id produced by op_stage")
        parser.add_argument("--min-coverage", type=float, default=0.99, help="Minimum BNF mapping coverage (default: 0.99)")
        parser.add_argument("--keep-staging", action="store_true", help="Do not delete staging rows after promotion")
        parser.add_argument("--dry-run", action="store_true", help="Run validations only; do not upsert")

    def handle(self, *args, **opts):
        run_id: str = opts["run_id"]
        min_coverage: float = opts["min_coverage"]
        keep_staging: bool = opts["keep_staging"]
        dry_run: bool = opts["dry_run"]

        qs = OpPrescribingMonthlyStaging.objects.filter(ingestion_run_id=run_id)

        count = qs.count()
        if count == 0:
            self.stdout.write(self.style.ERROR(f"No staging rows found for run_id={run_id}"))
            return

        self.stdout.write(self.style.SUCCESS(f"Promoting run_id={run_id}, staging rows={count}"))

        # 1) Duplicate key check
        dupes = (
            qs.values("bnf_code", "org_type", "org_code", "month")
              .annotate(n=Count("id"))
              .filter(n__gt=1)
              .count()
        )
        if dupes:
            self.stdout.write(self.style.ERROR(f"Validation failed: {dupes} duplicate key groups in staging"))
            return

        # 2) Mapping coverage check
        staged_codes_qs = qs.values_list("bnf_code", flat=True).distinct()
        total_codes = staged_codes_qs.count()
        mapped_codes = BnfPresentation.objects.filter(bnf_code__in=staged_codes_qs).count()
        coverage = (mapped_codes / total_codes) if total_codes else 0.0

        self.stdout.write(f"Mapping coverage: {mapped_codes}/{total_codes} = {coverage:.2%}")
        if coverage < min_coverage:
            self.stdout.write(self.style.ERROR(f"Validation failed: coverage < {min_coverage:.0%}"))
            return

        # 3) Basic sanity checks
        bad_items = qs.filter(items__lt=0).count()
        if bad_items:
            self.stdout.write(self.style.ERROR(f"Validation failed: {bad_items} rows with items < 0"))
            return

        self.stdout.write(self.style.SUCCESS("Validation passed."))

        if dry_run:
            self.stdout.write(self.style.WARNING("Dry run enabled: skipping upsert."))
            return

        # 4) Upsert to main
        upserted = self.upsert_main(qs)
        self.stdout.write(self.style.SUCCESS(f"Upserted rows: {upserted}"))

        # 5) Clear staging (optional)
        if not keep_staging:
            deleted, _ = qs.delete()
            self.stdout.write(self.style.SUCCESS(f"Cleared staging rows: {deleted}"))
        else:
            self.stdout.write(self.style.WARNING("keep-staging enabled: staging not cleared."))

    def upsert_main(self, staging_qs) -> int:
        """
        Requires Django 4.1+ for bulk_create(update_conflicts=True).
        """
        bnf_codes = list(staging_qs.values_list("bnf_code", flat=True).distinct())

        # Resolve TariffItem objects once
        tariff_map: Dict[str, TariffItem] = {
            t.bnf_code: t for t in TariffItem.objects.filter(bnf_code__in=bnf_codes).only("bnf_code")
        }

        objs: List[OpPrescribingMonthly] = []
        for r in staging_qs.iterator(chunk_size=5000):
            ti = tariff_map.get(r.bnf_code)
            if not ti:
                continue  # shouldn't happen after validation
            objs.append(
                OpPrescribingMonthly(
                    tariff_item=ti,
                    org_type=r.org_type,
                    org_code=r.org_code,
                    month=r.month,
                    items=r.items,
                    quantity=r.quantity,
                    actual_cost_pence=r.actual_cost_pence,
                    row_name=r.row_name,
                )
            )

        if not objs:
            return 0

        with transaction.atomic():
            OpPrescribingMonthly.objects.bulk_create(
                objs,
                batch_size=2000,
                update_conflicts=True,
                unique_fields=["tariff_item", "org_type", "org_code", "month"],
                update_fields=["items", "quantity", "actual_cost_pence", "row_name", "updated_at"],
            )

        return len(objs)
