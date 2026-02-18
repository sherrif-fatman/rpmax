#docker compose exec backend python manage.py import_dt_concessions --file concession_data/dt_conc_feb26.csv --truncate-month

import csv
import os
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from typing import Optional, Tuple, List

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from dmd.models.maindb import Vmpp, DtConcession


DEFAULT_RELATIVE_CSV_PATH = os.path.join("concession_data", "dt_conc_feb26.csv")


def parse_month_to_first_of_month(value: str) -> date:
    """
    Accepts e.g. '01/02/2026' or '2026-02-01' and normalises to first-of-month date.
    """
    value = (value or "").strip()
    if not value:
        raise ValueError("month is blank")

    # Try common formats
    dt: Optional[datetime] = None
    for fmt in ("%d/%m/%Y", "%Y-%m-%d", "%d-%m-%Y"):
        try:
            dt = datetime.strptime(value, fmt)
            break
        except ValueError:
            continue

    if dt is None:
        raise ValueError(f"month '{value}' is not a recognised date format")

    return date(dt.year, dt.month, 1)


def parse_pence_int(value: str) -> int:
    """
    Concession prices are stored in pence (integer). Accepts '137' etc.
    """
    v = (value or "").strip()
    if not v:
        raise ValueError("concession_price is blank")

    # allow values like "137.0" (from Excel) but force to int pence
    try:
        n = Decimal(v)
    except Exception as e:
        raise ValueError(f"concession_price '{v}' is not numeric") from e

    if n != n.to_integral_value():
        raise ValueError(f"concession_price '{v}' must be an integer number of pence")

    i = int(n)
    if i <= 0:
        raise ValueError(f"concession_price '{v}' must be > 0")

    return i


def parse_vppid(value: str) -> str:
    """
    Keep VPPID as string to avoid int overflow / formatting issues.
    """
    v = (value or "").strip()
    if not v:
        raise ValueError("vppid is blank")

    # Accept digits only
    if not v.isdigit():
        raise ValueError(f"vppid '{v}' must be digits only")

    return v


@dataclass
class RowIssue:
    line_no: int
    reason: str
    raw: dict


class Command(BaseCommand):
    help = "Import NHSBSA concession prices (stored in pence) into DtConcession."

    def add_arguments(self, parser):
        parser.add_argument(
            "--file",
            dest="file",
            default=None,
            help="Path to CSV file (default: rpmax/backend/concession_data/dt_conc_feb26.csv)",
        )
        parser.add_argument(
            "--truncate-month",
            action="store_true",
            help="Delete existing concessions for the month(s) present in the CSV before importing.",
        )
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Validate and report what would happen, without writing to the database.",
        )

    @transaction.atomic
    def handle(self, *args, **options):
        file_arg = options["file"]
        truncate_month = bool(options["truncate_month"])
        dry_run = bool(options["dry_run"])

        # Resolve default file path relative to project BASE_DIR
        if file_arg:
            csv_path = file_arg
        else:
            csv_path = os.path.join(getattr(settings, "BASE_DIR", os.getcwd()), DEFAULT_RELATIVE_CSV_PATH)

        if not os.path.exists(csv_path):
            raise CommandError(f"CSV not found: {csv_path}")

        self.stdout.write(f"Reading concessions CSV: {csv_path}")

        issues: List[RowIssue] = []
        parsed_rows: List[Tuple[str, int, date]] = []  # (vppid, price_pence, month)

        with open(csv_path, newline="", encoding="utf-8-sig") as f:
            reader = csv.DictReader(f)
            required = {"vppid", "concession_price", "month"}
            if not reader.fieldnames:
                raise CommandError("CSV has no header row.")
            missing_cols = required - set(h.strip() for h in reader.fieldnames)
            if missing_cols:
                raise CommandError(f"CSV missing required columns: {sorted(missing_cols)}")

            for idx, row in enumerate(reader, start=2):  # start=2 because header is line 1
                try:
                    vppid = parse_vppid(row.get("vppid"))
                    price_pence = parse_pence_int(row.get("concession_price"))
                    month = parse_month_to_first_of_month(row.get("month"))
                    parsed_rows.append((vppid, price_pence, month))
                except Exception as e:
                    issues.append(RowIssue(line_no=idx, reason=str(e), raw=row))

        if issues:
            self.stdout.write(self.style.ERROR(f"Found {len(issues)} invalid row(s)."))
            for it in issues[:20]:
                self.stdout.write(self.style.ERROR(f"  Line {it.line_no}: {it.reason} | {it.raw}"))
            if len(issues) > 20:
                self.stdout.write(self.style.ERROR(f"  ... and {len(issues) - 20} more"))
            raise CommandError("Fix CSV issues before importing.")

        if not parsed_rows:
            self.stdout.write(self.style.WARNING("No data rows found. Nothing to import."))
            return

        months_in_file = sorted({m for _, _, m in parsed_rows})
        self.stdout.write(f"Months detected in file: {', '.join(m.isoformat() for m in months_in_file)}")
        self.stdout.write(f"Rows parsed: {len(parsed_rows)}")

        # Validate Vmpp existence
        vppids = [v for v, _, _ in parsed_rows]
        existing = set(Vmpp.objects.filter(vppid__in=vppids).values_list("vppid", flat=True))
        missing = sorted(set(vppids) - existing)
        if missing:
            # In a strict pipeline, fail. (You can relax this later if you want.)
            raise CommandError(
                f"{len(missing)} VPPID(s) not found in Vmpp. First 20 missing: {missing[:20]}"
            )

        if dry_run:
            self.stdout.write(self.style.SUCCESS("Dry-run OK: all rows valid, all VPPIDs exist. No DB writes."))
            return

        if truncate_month:
            deleted = DtConcession.objects.filter(month__in=months_in_file).delete()
            self.stdout.write(f"Truncate-month enabled. Deleted concessions rows: {deleted[0]}")

        # Upsert row-by-row (small dataset; simple and safe)
        created = 0
        updated = 0
        for vppid, price_pence, month in parsed_rows:
            vmpp = Vmpp.objects.get(vppid=vppid)
            obj, was_created = DtConcession.objects.update_or_create(
                vmpp=vmpp,
                month=month,
                defaults={"price": price_pence},  # pence stored as integer/decimal depending on your model field
            )
            if was_created:
                created += 1
            else:
                updated += 1

        self.stdout.write(self.style.SUCCESS(f"Import complete. Created: {created}, Updated: {updated}"))
