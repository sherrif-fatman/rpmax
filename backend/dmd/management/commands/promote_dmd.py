from __future__ import annotations

from decimal import Decimal, InvalidOperation
from typing import Optional

from django.core.management.base import BaseCommand
from django.db import transaction

from dmd.models import (
    # staging
    StgDtInfo,
    StgVmpp,
    StgAmppType,
    StgPriceInfoType,
    StgAmpType,
    StgSupplier,
    StgReimbInfoType,
    StgGtin,

    # main
    Supplier,
    Amp,
    Vmpp,
    DtInfo,
    Ampp,
    Price,
    DtPriceHistory,
)


def _to_decimal(value: Optional[str]) -> Optional[Decimal]:
    if value in (None, ""):
        return None
    try:
        return Decimal(str(value).strip())
    except (InvalidOperation, ValueError):
        return None


def _to_pence(value: Optional[str]) -> Optional[int]:
    dec = _to_decimal(value)
    if dec is None:
        return None
    return int(dec * 100)


class Command(BaseCommand):
    help = "Promote dm+d staging tables into main dm+d tables"

    def add_arguments(self, parser):
        parser.add_argument(
            "--dt-month",
            type=str,
            default=None,
            help="Optional history month for DtPriceHistory, format YYYY-MM-01",
        )

    def handle(self, *args, **opts):
        dt_month = opts.get("dt_month")

        self.stdout.write("Starting dm+d promotion pipeline...")

        self.promote_suppliers()
        self.promote_vmpps()
        self.promote_amps()
        self.promote_dtinfo()
        self.promote_ampps()
        self.promote_prices()

        if dt_month:
            self.promote_dt_price_history(dt_month)
        else:
            self.stdout.write(
                self.style.WARNING("Skipping DtPriceHistory promotion because --dt-month was not supplied.")
            )

        self.stdout.write(self.style.SUCCESS("dm+d promotion pipeline complete."))

    @transaction.atomic
    def promote_suppliers(self):
        created = 0
        updated = 0

        for row in StgSupplier.objects.all().iterator(chunk_size=5000):
            if not row.cd:
                continue

            _, was_created = Supplier.objects.update_or_create(
                cd=row.cd,
                defaults={
                    "desc": row.desc,
                },
            )

            if was_created:
                created += 1
            else:
                updated += 1

        self.stdout.write(self.style.SUCCESS(
            f"Supplier: created={created}, updated={updated}"
        ))

    @transaction.atomic
    def promote_vmpps(self):
        created = 0
        updated = 0

        for row in StgVmpp.objects.all().iterator(chunk_size=5000):
            if not row.vppid:
                continue

            raw = row.raw or {}

            _, was_created = Vmpp.objects.update_or_create(
                vppid=row.vppid,
                defaults={
                    "vpid": row.vpid,
                    "pack_size": row.qtval,
                    "nm": raw.get("NM"),
                    "abbrevnm": raw.get("ABBREVNM"),
                },
            )

            if was_created:
                created += 1
            else:
                updated += 1

        self.stdout.write(self.style.SUCCESS(
            f"Vmpp: created={created}, updated={updated}"
        ))

    @transaction.atomic
    def promote_amps(self):
        created = 0
        updated = 0
        missing_supplier = 0

        supplier_map = {
            s.cd: s
            for s in Supplier.objects.all().only("cd")
        }

        for row in StgAmpType.objects.all().iterator(chunk_size=5000):
            if not row.apid:
                continue

            supplier = supplier_map.get(row.suppcd)
            if not supplier:
                missing_supplier += 1
                continue

            _, was_created = Amp.objects.update_or_create(
                apid=row.apid,
                defaults={
                    "supplier": supplier,
                },
            )

            if was_created:
                created += 1
            else:
                updated += 1

        self.stdout.write(self.style.SUCCESS(
            f"Amp: created={created}, updated={updated}, missing_supplier={missing_supplier}"
        ))

    @transaction.atomic
    def promote_dtinfo(self):
        created = 0
        updated = 0
        missing_vmpp = 0
        invalid_price = 0

        vmpp_map = {
            v.vppid: v
            for v in Vmpp.objects.all().only("vppid")
        }

        for row in StgDtInfo.objects.all().iterator(chunk_size=5000):
            if not row.vppid:
                continue

            vmpp = vmpp_map.get(row.vppid)
            if not vmpp:
                missing_vmpp += 1
                continue

            raw = row.raw or {}
            price = _to_decimal(row.price_raw)

            if row.price_raw not in (None, "") and price is None:
                invalid_price += 1

            _, was_created = DtInfo.objects.update_or_create(
                vmpp=vmpp,
                defaults={
                    "price": price,
                    "pay_catcd": raw.get("PAY_CATCD"),
                    "dt": raw.get("DT"),
                },
            )

            if was_created:
                created += 1
            else:
                updated += 1

        self.stdout.write(self.style.SUCCESS(
            f"DtInfo: created={created}, updated={updated}, missing_vmpp={missing_vmpp}, invalid_price={invalid_price}"
        ))

    @transaction.atomic
    def promote_ampps(self):
        created = 0
        updated = 0
        missing_vmpp = 0
        missing_amp = 0

        vmpp_map = {
            v.vppid: v
            for v in Vmpp.objects.all().only("vppid")
        }
        amp_map = {
            a.apid: a
            for a in Amp.objects.all().only("apid")
        }
        reimb_map = {
            row.appid: row.spec_contcd
            for row in StgReimbInfoType.objects.exclude(appid__isnull=True).exclude(spec_contcd__isnull=True)
        }
        gtin_map = self._build_gtin_map()

        for row in StgAmppType.objects.all().iterator(chunk_size=5000):
            if not row.appid:
                continue

            vmpp = vmpp_map.get(row.vppid)
            if not vmpp:
                missing_vmpp += 1
                continue

            amp = amp_map.get(row.apid)
            if not amp:
                missing_amp += 1
                continue

            raw = row.raw or {}

            _, was_created = Ampp.objects.update_or_create(
                appid=row.appid,
                defaults={
                    "vmpp": vmpp,
                    "amp": amp,
                    "nm": raw.get("NM"),
                    "abbrevnm": raw.get("ABBREVNM"),
                    "gtin": gtin_map.get(row.appid),
                    "legal_catcd": row.legal_catcd,
                    "spec_contcd": reimb_map.get(row.appid),
                },
            )

            if was_created:
                created += 1
            else:
                updated += 1

        self.stdout.write(self.style.SUCCESS(
            f"Ampp: created={created}, updated={updated}, missing_vmpp={missing_vmpp}, missing_amp={missing_amp}"
        ))

    @transaction.atomic
    def promote_prices(self):
        created = 0
        updated = 0
        missing_ampp = 0
        invalid_price = 0

        ampp_map = {
            a.appid: a
            for a in Ampp.objects.all().only("appid")
        }

        for row in StgPriceInfoType.objects.all().iterator(chunk_size=5000):
            if not row.appid:
                continue

            ampp = ampp_map.get(row.appid)
            if not ampp:
                missing_ampp += 1
                continue

            price = _to_decimal(row.price_raw)
            if row.price_raw not in (None, "") and price is None:
                invalid_price += 1

            _, was_created = Price.objects.update_or_create(
                ampp=ampp,
                defaults={
                    "price": price,
                    "pricedt": row.pricedt,
                },
            )

            if was_created:
                created += 1
            else:
                updated += 1

        self.stdout.write(self.style.SUCCESS(
            f"Price: created={created}, updated={updated}, missing_ampp={missing_ampp}, invalid_price={invalid_price}"
        ))

    @transaction.atomic
    def promote_dt_price_history(self, dt_month: str):
        created = 0
        updated = 0
        missing_vmpp = 0
        invalid_price = 0

        vmpp_map = {
            v.vppid: v
            for v in Vmpp.objects.all().only("vppid")
        }

        for row in StgDtInfo.objects.all().iterator(chunk_size=5000):
            if not row.vppid:
                continue

            vmpp = vmpp_map.get(row.vppid)
            if not vmpp:
                missing_vmpp += 1
                continue

            dt_price = _to_decimal(row.price_raw)
            dt_price_pence = _to_pence(row.price_raw)

            if dt_price is None or dt_price_pence is None:
                invalid_price += 1
                continue

            _, was_created = DtPriceHistory.objects.update_or_create(
                vmpp=vmpp,
                dt_month=dt_month,
                defaults={
                    "dt_price": dt_price,
                    "dt_price_pence": dt_price_pence,
                },
            )

            if was_created:
                created += 1
            else:
                updated += 1

        self.stdout.write(self.style.SUCCESS(
            f"DtPriceHistory: created={created}, updated={updated}, missing_vmpp={missing_vmpp}, invalid_price={invalid_price}"
        ))

    def _build_gtin_map(self):
        """
        Returns { amppid/appid: gtin } using the first non-empty GTIN found.
        GTIN rows link to Ampp via StgGtin.amppid == Ampp.appid in your current staging.
        """
        gtin_map = {}

        for row in StgGtin.objects.exclude(amppid__isnull=True).exclude(gtin__isnull=True).iterator(chunk_size=5000):
            if row.amppid and row.gtin and row.amppid not in gtin_map:
                gtin_map[row.amppid] = row.gtin

        return gtin_map