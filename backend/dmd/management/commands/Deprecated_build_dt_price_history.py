#docker compose exec backend python manage.py build_dt_price_history --upsert

from __future__ import annotations

from datetime import date
from decimal import Decimal, InvalidOperation
from typing import Optional

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.db.models import Count

from dmd.models import Vmpp, StgDtInfoMonthly, DtPriceHistory


def parse_dt_pence(price_raw: Optional[str]) -> Optional[int]:
    """
    DT 'PRICE' in your DtInfo sheet is pence-as-integer (e.g. '3153' == £31.53).

    This parser:
    - strips currency/commas/trailing markers
    - returns int pence if it's a whole number
    - if a decimal is present, treats it as pounds and converts to pence (for robustness)
    """
    if price_raw is None:
        return None

    s = str(price_raw).strip().replace("£", "").replace(",", "")

    # strip trailing non-numeric markers (common in extracts)
    while s and not (s[-1].isdigit() or s[-1] == "."):
        s = s[:-1].strip()

    if not s:
        return None

    # If decimal present, assume pounds -> convert to pence
    if "." in s:
        try:
            pounds = Decimal(s)
        except InvalidOperation:
            return None
        # convert to pence (round half up to nearest penny)
        return int((pounds * Decimal("100")).quantize(Decimal("1")))

    # Otherwise expect integer pence
    if not s.isdigit():
        return None
    return int(s)


def pence_to_gbp_decimal(pence: int) -> Decimal:
    """
    Store dt_price as Decimal pounds with 4dp to match your model:
    DecimalField(max_digits=14, decimal_places=4)
    """
    return (Decimal(pence) / Decimal("100")).quantize(Decimal("0.0001"))


def parse_dt_month(month_arg: Optional[str]) -> date:
    try:
        y, m = month_arg.split("-")  # type: ignore[union-attr]
        return date(int(y), int(m), 1)
    except Exception:
        raise CommandError("--month must be YYYY-MM (e.g. 2025-08)")


class Command(BaseCommand):
    help = "Populate rp_dt_price_history from stg_dt_info_monthly (all months or a single month)."

    def add_arguments(self, parser):
        parser.add_argument(
            "--month",
            help="Optional YYYY-MM to build only one month (e.g. 2025-08). If omitted, builds all months.",
        )
        parser.add_argument(
            "--truncate-month",
            action="store_true",
            help="Delete rp_dt_price_history rows for that dt_month before rebuilding (requires --month).",
        )
        parser.add_argument(
            "--upsert",
            action="store_true",
            help="Update existing (vmpp, dt_month) rows (slower but safe for reruns).",
        )
        parser.add_argument("--chunk", type=int, default=5000)

    @transaction.atomic
    def handle(self, *args, **opts):
        month = opts.get("month")
        truncate_month = bool(opts.get("truncate_month"))
        upsert = bool(opts.get("upsert"))
        chunk = int(opts.get("chunk") or 5000)

        if truncate_month and not month:
            raise CommandError("--truncate-month requires --month YYYY-MM")

        qs = StgDtInfoMonthly.objects.all().only("vppid", "dt_month", "price_raw")

        if month:
            dt_month = parse_dt_month(month)
            qs = qs.filter(dt_month=dt_month)

            if truncate_month:
                deleted, _ = DtPriceHistory.objects.filter(dt_month=dt_month).delete()
                self.stdout.write(self.style.WARNING(
                    f"🧹 Deleted {deleted} history rows for dt_month={dt_month}"
                ))

        total = qs.count()
        if total == 0:
            self.stdout.write(self.style.WARNING("No staging rows matched. Nothing to do."))
            return

        # Build existence set to avoid FK errors (Vmpp PK == vppid)
        vppids = list(
            qs.exclude(vppid__isnull=True)
              .values_list("vppid", flat=True)
              .distinct()
        )
        existing_vppids = set(
            Vmpp.objects.filter(vppid__in=vppids).values_list("vppid", flat=True)
        )

        created = updated = missing_vmpp = bad_price = blank_price = 0
        batch = []

        def flush_batch():
            nonlocal created, updated, batch
            if not batch:
                return

            if upsert:
                for row in batch:
                    _, was_created = DtPriceHistory.objects.update_or_create(
                        vmpp_id=row["vppid"],
                        dt_month=row["dt_month"],
                        defaults={
                            "dt_price": row["dt_price"],
                            "dt_price_pence": row["dt_price_pence"],
                        },
                    )
                    created += 1 if was_created else 0
                    updated += 0 if was_created else 1
            else:
                DtPriceHistory.objects.bulk_create(
                    [DtPriceHistory(
                        vmpp_id=row["vppid"],
                        dt_month=row["dt_month"],
                        dt_price=row["dt_price"],
                        dt_price_pence=row["dt_price_pence"],
                    ) for row in batch],
                    batch_size=chunk,
                    ignore_conflicts=True,  # relies on uniq_vmpp_dtmonth
                )
                created += len(batch)

            batch = []

        for r in qs.iterator(chunk_size=chunk):
            if not r.vppid or r.vppid not in existing_vppids:
                missing_vmpp += 1
                continue

            # Blank prices are normal in DtInfo; skip without counting as "bad"
            if r.price_raw is None or str(r.price_raw).strip() == "":
                blank_price += 1
                continue

            pence = parse_dt_pence(r.price_raw)
            if pence is None:
                bad_price += 1
                continue

            batch.append({
                "vppid": r.vppid,
                "dt_month": r.dt_month,
                "dt_price": pence_to_gbp_decimal(pence),
                "dt_price_pence": pence,
            })

            if len(batch) >= chunk:
                flush_batch()

        flush_batch()

        self.stdout.write(self.style.SUCCESS(
            f"✅ Done. staging_rows={total} created≈{created} updated={updated} "
            f"missing_vmpp={missing_vmpp} blank_price={blank_price} bad_price={bad_price}"
        ))

        out = (DtPriceHistory.objects.values("dt_month")
               .annotate(n=Count("id"))
               .order_by("dt_month"))
        self.stdout.write(f"Target counts by month: {list(out)}")


