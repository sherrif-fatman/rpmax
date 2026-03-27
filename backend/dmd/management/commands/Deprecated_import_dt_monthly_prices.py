
#management command to uppdate staging tables
#docker compose exec backend python manage.py import_dt_monthly_prices concession_data/feb_conc_1902.csv



import csv
import uuid
from datetime import date
from pathlib import Path
from decimal import Decimal, InvalidOperation
from django.core.management.base import BaseCommand, CommandError
from dmd.models.staging import StgDtMonthlyPrice


#normalises VPPID if excel decides to use scientific notation
def normalize_vppid(raw: str) -> str:
    s = (raw or "").strip()
    if not s:
        return s
    try:
        # Handles "1.08701E+15" and plain integers
        d = Decimal(s)
        # format without scientific notation
        as_int = f"{d:.0f}"
        return as_int
    except (InvalidOperation, ValueError):
        return s


def parse_month(v: str) -> date:
    # CSV provides YYYY-MM-01, but normalize anyway
    v = (v or "").strip()
    y, m, _d = v.split("-")
    return date(int(y), int(m), 1)


def parse_int_or_none(v: str):
    v = (v or "").strip()
    if v == "" or v.lower() in {"null", "none", "na"}:
        return None
    # spreadsheet exports sometimes turn ints into floats like "556.0"
    return int(float(v))


class Command(BaseCommand):
    help = "Stage OpenPrescribing monthly DT+concession prices into StgDtMonthlyPrice (no maindb write)."

    def add_arguments(self, parser):
        parser.add_argument("csv_path", type=str)
        parser.add_argument("--batch-size", type=int, default=5000)
        parser.add_argument("--dry-run", action="store_true", default=False)

    def handle(self, *args, **opts):
        csv_path = Path(opts["csv_path"])
        batch_size = opts["batch_size"]
        dry_run = opts["dry_run"]

        if not csv_path.exists():
            raise CommandError(f"CSV not found: {csv_path}")

        batch_id = uuid.uuid4()
        source_filename = csv_path.name

        total_rows = 0
        staged_rows = 0
        skipped_rows = 0

        to_create = []

        with csv_path.open("r", newline="", encoding="utf-8-sig") as f:
            reader = csv.DictReader(f)
            required = {"vmpp_id", "date", "price_pence", "concession", "tariff_category", "vmpp"}

            if not reader.fieldnames or not required.issubset(set(reader.fieldnames)):
                raise CommandError(f"CSV headers mismatch. Found: {reader.fieldnames}")

            for i, row in enumerate(reader, start=1):
                total_rows += 1
                try:
                    vmpp_id = normalize_vppid(str(row["vmpp_id"]))
                    month = parse_month(row["date"])

                    dt_price_pence = parse_int_or_none(row["price_pence"])
                    if dt_price_pence is None:
                        skipped_rows += 1
                        continue

                    conc = parse_int_or_none(row["concession"])
                    tc = (row["tariff_category"] or "").strip()
                    name = (row["vmpp"] or "").strip()

                    to_create.append(
                        StgDtMonthlyPrice(
                            import_batch_id=batch_id,
                            source_filename=source_filename,
                            row_num=i,
                            vmpp_id=vmpp_id,
                            month=month,
                            dt_price_pence=dt_price_pence,
                            concession_price_pence=conc,
                            tariff_category=tc,
                            vmpp_name=name,
                        )
                    )
                except Exception:
                    skipped_rows += 1
                    continue

                if len(to_create) >= batch_size:
                    if not dry_run:
                        StgDtMonthlyPrice.objects.bulk_create(to_create, batch_size=batch_size)
                    staged_rows += len(to_create)
                    to_create = []

        if to_create:
            if not dry_run:
                StgDtMonthlyPrice.objects.bulk_create(to_create, batch_size=batch_size)
            staged_rows += len(to_create)

        self.stdout.write(
            self.style.SUCCESS(
                f"batch_id={batch_id} total={total_rows} staged={staged_rows} skipped={skipped_rows} dry_run={dry_run}"
            )
        )

