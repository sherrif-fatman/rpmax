#docker compose exec backend python manage.py tariffitems_bnf_vppid_staging \--file concession_data/bnf_to_vppid.csv


import csv
import uuid
from pathlib import Path
from django.core.management.base import BaseCommand, CommandError
from django.db.models import Count
from dmd.utils.identifiers import normalise_vppid
from dmd.models.staging import TariffItemStaging


class Command(BaseCommand):
    help = "Stage BNF -> VPPID mapping CSV into TariffItemStaging (allows 1:many)."

    def add_arguments(self, parser):
        parser.add_argument("--file", required=True)
        parser.add_argument("--run-id", default="")
        parser.add_argument("--batch-size", type=int, default=5000)
        parser.add_argument("--clear-run", action="store_true", help="Delete any existing staging rows for this run-id first")
        parser.add_argument("--dry-run", action="store_true", default=False)

    def handle(self, *args, **opts):
        file_path = Path(opts["file"])
        run_id = opts["run_id"] or str(uuid.uuid4())
        batch_size = int(opts["batch_size"])
        clear_run = bool(opts["clear_run"])
        dry_run = bool(opts["dry_run"])

        if not file_path.exists():
            raise CommandError(f"File not found: {file_path}")

        self.stdout.write(self.style.SUCCESS(f"Staging TariffItem CSV run_id={run_id} file={file_path}"))

        if clear_run and not dry_run:
            TariffItemStaging.objects.filter(ingestion_run_id=run_id).delete()

        total_rows = 0
        staged_rows = 0
        skipped_rows = 0
        missing_bnf = 0
        missing_vmpp = 0

        to_create = []

        def flush():
            nonlocal staged_rows, to_create
            if not to_create:
                return
            if not dry_run:
                TariffItemStaging.objects.bulk_create(to_create, batch_size=batch_size)
            staged_rows += len(to_create)
            to_create = []

        with file_path.open("r", newline="", encoding="utf-8-sig") as f:
            reader = csv.DictReader(f)
            if not reader.fieldnames:
                raise CommandError("CSV has no header row.")

            required = {"bnf_code", "vmpp_id"}
            if not required.issubset(set(reader.fieldnames)):
                raise CommandError(f"CSV headers mismatch. Found: {reader.fieldnames}, required: {sorted(required)}")

            for i, row in enumerate(reader, start=1):
                total_rows += 1

                bnf = (row.get("bnf_code") or "").strip()
                if not bnf:
                    missing_bnf += 1
                    skipped_rows += 1
                    continue

                vmpp_raw = row.get("vmpp_id")
                vmpp = normalise_vppid(vmpp_raw)

                if not vmpp:
                    missing_vmpp += 1
                    skipped_rows += 1
                    continue

                to_create.append(
                    TariffItemStaging(
                        ingestion_run_id=run_id,
                        row_num=i,
                        bnf_code=bnf,
                        vmpp_id=vmpp,
                    )
                )

                if len(to_create) >= batch_size:
                    flush()

        flush()

        # Info-only summary: how many BNF codes map to >1 VPPID in this run
        multi = (
            TariffItemStaging.objects.filter(ingestion_run_id=run_id)
            .values("bnf_code")
            .annotate(n=Count("id"))
            .filter(n__gt=1)
            .count()
        ) if not dry_run else None

        self.stdout.write(
            self.style.SUCCESS(
                f"Done. total_rows={total_rows} staged_rows={staged_rows} skipped_rows={skipped_rows} "
                f"missing_bnf={missing_bnf} missing_vmpp={missing_vmpp} dry_run={dry_run}"
            )
        )
        if multi is not None:
            self.stdout.write(self.style.WARNING(f"BNF codes with >1 VPPID (expected): {multi}"))
        self.stdout.write(self.style.SUCCESS(f"Run ID: {run_id}"))