from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from typing import Any

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from dmd.models.staging import StgDtInfoMonthly, StgDtMonthlyPrice
from dmd.models.maindb import DtConcession, Vmpp


def parse_month(month_str: str) -> date:
    try:
        dt = datetime.strptime(month_str, "%Y-%m")
        return date(dt.year, dt.month, 1)
    except ValueError:
        raise CommandError("--month must be in YYYY-MM format, e.g. 2026-03")


def to_decimal(value: str | None) -> Decimal | None:
    if value in (None, ""):
        return None
    try:
        return Decimal(str(value).strip())
    except (InvalidOperation, ValueError):
        return None


def decimal_to_pence(value: Decimal | None) -> int | None:
    if value is None:
        return None
    return int(value)


def normalize_tariff_category(raw_pay_catcd: Any, raw_dt: Any) -> str:
    pay_cat = str(raw_pay_catcd).strip() if raw_pay_catcd not in (None, "") else ""
    dt_val = str(raw_dt).strip() if raw_dt not in (None, "") else ""

    pay_cat_map = {
        "0001": "A",
        "0003": "C",
        "0011": "M",
        "0012": "VIIIB",
        "0013": "VIIIC",
        "0013": "VIIID",
        "0015": "H",
    }

    if pay_cat in pay_cat_map:
        return pay_cat_map[pay_cat]

    dt_upper = dt_val.upper()
    if dt_upper in {"A", "C", "M", "H"}:
        return dt_upper

    return ""


class Command(BaseCommand):
    help = (
        "Build normalized monthly DT stage rows in stg_dt_monthly_price "
        "from stg_dt_info_monthly, optionally overlaying concession prices."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--month",
            required=True,
            help="Target DT month in YYYY-MM format, e.g. 2026-03",
        )
        parser.add_argument(
            "--truncate-month",
            action="store_true",
            help="Delete existing stg_dt_monthly_price rows for this month before rebuilding",
        )
        parser.add_argument(
            "--chunk",
            type=int,
            default=5000,
            help="Bulk insert batch size",
        )

    @transaction.atomic
    def handle(self, *args, **opts):
        month = parse_month(opts["month"])
        chunk_size: int = opts["chunk"]
        truncate_month: bool = opts["truncate_month"]

        src_qs = (
            StgDtInfoMonthly.objects
            .filter(dt_month=month)
            .order_by("row_num")
        )

        source_count = src_qs.count()
        if source_count == 0:
            raise CommandError(
                f"No rows found in stg_dt_info_monthly for dt_month={month}. "
                f"Run the monthly import first."
            )

        if truncate_month:
            deleted, _ = StgDtMonthlyPrice.objects.filter(month=month).delete()
            self.stdout.write(
                self.style.WARNING(
                    f"🧹 Deleted {deleted} existing stg_dt_monthly_price rows for month={month}"
                )
            )

        import_batch_id = uuid.uuid4()

        vmpp_map = {
            v["vppid"]: v["nm"]
            for v in Vmpp.objects.values("vppid", "nm")
        }

        concession_map = {
            row["vmpp_id"]: row["price_pence"]
            for row in (
                DtConcession.objects
                .filter(month=month, is_active=True)
                .exclude(price_pence__isnull=True)
                .values("vmpp_id", "price_pence")
            )
        }

        to_create: list[StgDtMonthlyPrice] = []

        created_rows = 0
        skipped_missing_vppid = 0
        skipped_invalid_price = 0

        for row in src_qs.iterator(chunk_size=chunk_size):
            if not row.vppid:
                skipped_missing_vppid += 1
                continue

            dec_price = to_decimal(row.price_raw)
            dt_price_pence = decimal_to_pence(dec_price)

            if dt_price_pence is None:
                skipped_invalid_price += 1
                continue

            raw = row.raw or {}
            tariff_category = normalize_tariff_category(
                raw.get("PAY_CATCD"),
                raw.get("DT"),
            )

            to_create.append(
                StgDtMonthlyPrice(
                    import_batch_id=import_batch_id,
                    source_filename=row.source_file or "",
                    row_num=row.row_num,
                    vmpp_id=row.vppid,
                    month=month,
                    dt_price_pence=dt_price_pence,
                    concession_price_pence=concession_map.get(row.vppid),
                    tariff_category=tariff_category,
                    vmpp_name=vmpp_map.get(row.vppid, "") or "",
                )
            )

            if len(to_create) >= chunk_size:
                StgDtMonthlyPrice.objects.bulk_create(to_create, batch_size=chunk_size)
                created_rows += len(to_create)
                to_create.clear()

        if to_create:
            StgDtMonthlyPrice.objects.bulk_create(to_create, batch_size=chunk_size)
            created_rows += len(to_create)

        self.stdout.write(
            self.style.SUCCESS(
                f"✅ Built stg_dt_monthly_price for month={month} | "
                f"batch_id={import_batch_id} | "
                f"created_rows={created_rows} | "
                f"source_rows={source_count} | "
                f"skipped_missing_vppid={skipped_missing_vppid} | "
                f"skipped_invalid_price={skipped_invalid_price} | "
                f"concession_matches={len(concession_map)}"
            )
        )