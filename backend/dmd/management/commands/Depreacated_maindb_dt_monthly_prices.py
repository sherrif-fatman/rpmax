#management command to uppdate maindb monthly table tables
#docker compose exec backend python manage.py maindb_dt_monthly_prices --batch-id INSERT BATCH ID HERE

from __future__ import annotations

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from dmd.models.staging import StgDtMonthlyPrice
from dmd.models.maindb import Vmpp, DtMonthlyPrice


def category_code(label: str | None) -> str | None:
    if not label:
        return None
    s = label.strip()
    if not s:
        return None
    last = s.split()[-1].strip()
    return last if 1 <= len(last) <= 2 else None


class Command(BaseCommand):
    help = "Promote staged DT monthly prices into maindb DtMonthlyPrice (UPSERT by vmpp+month)."

    def add_arguments(self, parser):
        parser.add_argument(
            "--batch-id",
            type=str,
            default=None,
            help="Staging batch UUID to promote. If omitted, promote latest batch.",
        )
        parser.add_argument("--batch-size", type=int, default=5000)
        parser.add_argument("--dry-run", action="store_true", default=False)

    def handle(self, *args, **opts):
        batch_id = opts["batch_id"]
        batch_size = opts["batch_size"]
        dry_run = opts["dry_run"]

        if not batch_id:
            batch_id = (
                StgDtMonthlyPrice.objects
                .order_by("-loaded_at")
                .values_list("import_batch_id", flat=True)
                .first()
            )
            if not batch_id:
                raise CommandError("No staging rows found to promote.")
        else:
            if not StgDtMonthlyPrice.objects.filter(import_batch_id=batch_id).exists():
                raise CommandError(f"No staging rows found for batch_id={batch_id}")

        total_staged = StgDtMonthlyPrice.objects.filter(import_batch_id=batch_id).count()

        stg_qs = (
            StgDtMonthlyPrice.objects
            .filter(import_batch_id=batch_id)
            .values("vmpp_id", "month", "dt_price_pence", "concession_price_pence", "tariff_category")
            .order_by("row_num")
        )

        offset = 0
        upserted = 0
        inserted = 0
        updated = 0
        missing_vmpp = 0

        with transaction.atomic():
            while True:
                chunk = list(stg_qs[offset: offset + batch_size])
                if not chunk:
                    break
                offset += batch_size

                vmpp_ids = {r["vmpp_id"] for r in chunk}
                vmpp_map = Vmpp.objects.filter(vppid__in=vmpp_ids).in_bulk(field_name="vppid")

                # Determine which keys already exist (for reporting only)
                # Note: months in this batch are usually the same, but we keep it generic.
                key_pairs = {(r["vmpp_id"], r["month"]) for r in chunk if r["vmpp_id"] in vmpp_map}
                existing_pairs = set(
                    DtMonthlyPrice.objects
                    .filter(vmpp_id__in=[k[0] for k in key_pairs], month__in=[k[1] for k in key_pairs])
                    .values_list("vmpp_id", "month")
                )

                to_upsert: list[DtMonthlyPrice] = []
                for r in chunk:
                    vppid = r["vmpp_id"]
                    if vppid not in vmpp_map:
                        missing_vmpp += 1
                        continue

                    month = r["month"]
                    label = (r["tariff_category"] or "").strip()

                    if (vppid, month) in existing_pairs:
                        updated += 1
                    else:
                        inserted += 1

                    to_upsert.append(
                        DtMonthlyPrice(
                            vmpp_id=vppid,
                            month=month,
                            dt_price_pence=r["dt_price_pence"],
                            concession_price_pence=r["concession_price_pence"],
                            tariff_category_code=category_code(label),
                            tariff_category_label=label or None,
                            source="openprescribing",
                        )
                    )

                if not to_upsert:
                    continue

                if dry_run:
                    upserted += len(to_upsert)
                else:
                    DtMonthlyPrice.objects.bulk_create(
                        to_upsert,
                        batch_size=batch_size,
                        update_conflicts=True,
                        unique_fields=["vmpp", "month"],
                        update_fields=[
                            "dt_price_pence",
                            "concession_price_pence",
                            "tariff_category_code",
                            "tariff_category_label",
                            "source",
                            "updated_at",
                        ],
                    )
                    upserted += len(to_upsert)

            if dry_run:
                transaction.set_rollback(True)

        self.stdout.write(self.style.SUCCESS(
            f"batch_id={batch_id} staged_rows={total_staged} upserted={upserted} "
            f"inserted={inserted} updated={updated} missing_vmpp={missing_vmpp} dry_run={dry_run}"
        ))

