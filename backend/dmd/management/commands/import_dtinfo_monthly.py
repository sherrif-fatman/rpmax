#python manage.py import_dtinfo_monthly /path/to/f_vmpp.xlsx --month 2025-03 --truncate-month
#python manage.py import_dtinfo_monthly /path/to/f_vmpp.xlsx --current --truncate-month


from __future__ import annotations

from pathlib import Path
from datetime import date
from typing import Any, Dict, Iterable, Optional

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from openpyxl import load_workbook

from dmd.models import StgDtInfoMonthly


SHEET_NAME = "DtInfo"
REQUIRED_COLUMNS = {
    "vppid": "VPPID",
    "price_raw": "PRICE",
}


def _norm_header(h: Any) -> str:
    return str(h).strip() if h is not None else ""


def _to_str(v: Any) -> Optional[str]:
    if v is None:
        return None
    s = str(v).strip()
    return s if s else None


def _header_index(headers: Iterable[str]) -> Dict[str, int]:
    return {h.lower(): i for i, h in enumerate(headers) if h}


def _parse_month_arg(month_arg: Optional[str], current: bool) -> date:
    if bool(month_arg) == bool(current):
        raise CommandError("Provide exactly one of --month or --current")

    if current:
        return date.today().replace(day=1)

    try:
        y, m = month_arg.split("-")  # type: ignore
        return date(int(y), int(m), 1)
    except Exception:
        raise CommandError("--month must be YYYY-MM (e.g. 2025-03)")


class Command(BaseCommand):
    help = "Import DtInfo (VPPID + PRICE) into stg_dt_info_monthly with forced dt_month."

    def add_arguments(self, parser):
        parser.add_argument(
            "path",
            type=str,
            help="Path (inside container) to f_vmpp.xlsx",
        )
        parser.add_argument("--month", help="Backfill month in YYYY-MM (e.g. 2025-03)")
        parser.add_argument("--current", action="store_true", help="Use current month (YYYY-MM-01)")
        parser.add_argument(
            "--truncate-month",
            action="store_true",
            help="Delete existing rows for this dt_month before importing",
        )
        parser.add_argument("--chunk", type=int, default=5000)

    @transaction.atomic
    def handle(self, *args, **opts):
        p = Path(opts["path"])
        chunk: int = opts["chunk"]

        if not p.exists() or not p.is_file() or p.suffix.lower() != ".xlsx":
            raise CommandError(f"Expected a .xlsx file. Got: {p}")

        dt_month = _parse_month_arg(opts.get("month"), bool(opts.get("current")))

        if opts.get("truncate_month"):
            deleted, _ = StgDtInfoMonthly.objects.filter(dt_month=dt_month).delete()
            self.stdout.write(self.style.WARNING(
                f"🧹 Deleted {deleted} existing rows for dt_month={dt_month}"
            ))

        self.stdout.write(f"📦 Reading workbook: {p.name}")
        wb = load_workbook(filename=str(p), read_only=True, data_only=True)

        if SHEET_NAME not in wb.sheetnames:
            raise CommandError(
                f"Sheet '{SHEET_NAME}' not found. Sheets available: {wb.sheetnames}"
            )

        ws = wb[SHEET_NAME]
        rows = ws.iter_rows(values_only=True)

        try:
            header_row = next(rows)
        except StopIteration:
            raise CommandError(f"Sheet '{SHEET_NAME}' is empty")

        headers = [_norm_header(h) for h in header_row]
        idx_map = _header_index(headers)

        col_idx: Dict[str, int] = {}
        missing = []

        for model_field, col_name in REQUIRED_COLUMNS.items():
            i = idx_map.get(col_name.lower())
            if i is None:
                missing.append(col_name)
            else:
                col_idx[model_field] = i

        if missing:
            raise CommandError(
                f"'{SHEET_NAME}' missing required columns: {missing}. Headers were: {headers}"
            )

        to_create = []
        row_num = 1  # header row

        for row in rows:
            row_num += 1

            vppid = _to_str(row[col_idx["vppid"]]) if col_idx["vppid"] < len(row) else None
            price_raw = _to_str(row[col_idx["price_raw"]]) if col_idx["price_raw"] < len(row) else None

            if not vppid and not price_raw:
                continue

            raw: Dict[str, Any] = {}
            for i in range(min(len(headers), len(row))):
                raw[headers[i]] = row[i]

            to_create.append(StgDtInfoMonthly(
                source_file=p.name,
                sheet_name=SHEET_NAME,
                row_num=row_num,
                raw=raw,
                vppid=vppid,
                dt_month=dt_month,
                price_raw=price_raw,
            ))

            if len(to_create) >= chunk:
                StgDtInfoMonthly.objects.bulk_create(to_create, batch_size=chunk)
                to_create.clear()

        if to_create:
            StgDtInfoMonthly.objects.bulk_create(to_create, batch_size=chunk)

        total = StgDtInfoMonthly.objects.filter(dt_month=dt_month).count()

        self.stdout.write(self.style.SUCCESS(
            f"✅ Imported DtInfo into stg_dt_info_monthly "
            f"for dt_month={dt_month}. Rows now stored for this month: {total}"
        ))

