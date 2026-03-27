#docker compose exec backend python manage.py normalise_maindb --truncate

from __future__ import annotations

from decimal import Decimal, InvalidOperation
from typing import Optional

from django.core.management.base import BaseCommand
from django.db import transaction, connection

from dmd.models import (
    # staging
    StgSupplier, StgAmpType, StgVmpp, StgDtInfo, StgAmppType, StgPriceInfoType, StgGtin,
    # normalized
    Supplier, Amp, Vmpp, DtInfo, Ampp, Price
)


def raw_get(stg_obj, key: str):
    if not stg_obj or not getattr(stg_obj, "raw", None):
        return None
    return stg_obj.raw.get(key)


def parse_decimal(v: Optional[str]) -> Optional[Decimal]:
    if v is None:
        return None
    s = str(v).strip()
    if not s:
        return None
    s = s.replace(",", "").replace("£", "")
    try:
        return Decimal(s)
    except (InvalidOperation, ValueError):
        return None


class Command(BaseCommand):
    help = "Normalize dm+d staging tables into clean relational core tables."

    def add_arguments(self, parser):
        parser.add_argument("--truncate", action="store_true", help="Truncate core tables before rebuild")

    @transaction.atomic
    def handle(self, *args, **opts):
        if opts["truncate"]:
            self.stdout.write("🧹 Truncating normalized tables (CASCADE)...")
            with connection.cursor() as cursor:
                    cursor.execute("""
                        TRUNCATE TABLE
                            dmd_price,
                            dmd_dt_info,
                            dmd_ampp,
                            dmd_amp,
                            dmd_supplier,
                            dmd_vmpp
                        CASCADE;
                    """)

        # 1) Supplier
        self.stdout.write("→ Loading Supplier...")

        stg_supp_qs = (
            StgSupplier.objects
            .exclude(cd__isnull=True).exclude(cd="")
            .only("cd", "desc")
        )

        Supplier.objects.bulk_create(
            [Supplier(cd=s.cd, desc=s.desc) for s in stg_supp_qs],
            batch_size=5000,
            ignore_conflicts=True,
        )

        self.stdout.write(f"  Supplier rows now: {Supplier.objects.count()}")

        # 2) AMP
        self.stdout.write("→ Loading Amp...")

        amp_base = (
            StgAmpType.objects
            .exclude(apid__isnull=True).exclude(apid="")
            .exclude(suppcd__isnull=True).exclude(suppcd="")
        )

        # Build a concrete python set (forces evaluation now, avoids weird subquery edge cases)
        valid_supp = set(Supplier.objects.values_list("cd", flat=True))

        # Identify any suppcd values not present (for debugging)
        missing = (
            amp_base.exclude(suppcd__in=valid_supp)
                    .values_list("suppcd", flat=True)
                    .distinct()[:10]
        )
        missing = list(missing)
        if missing:
            self.stdout.write(self.style.WARNING(f"  ⚠️ Missing suppliers referenced by AMP (sample): {missing}"))

        amp_qs = amp_base.filter(suppcd__in=valid_supp).only("apid", "suppcd")

        amps = [Amp(apid=a.apid, supplier_id=a.suppcd) for a in amp_qs]
        Amp.objects.bulk_create(amps, batch_size=5000, ignore_conflicts=True)

        # 3) VMPP
        self.stdout.write("→ Loading Vmpp...")
        Vmpp.objects.bulk_create(
            [
                Vmpp(
                    vppid=v.vppid,
                    nm=raw_get(v, "NM"),
                    abbrevnm=raw_get(v, "ABBREVNM"),
                )
                for v in StgVmpp.objects.all().only("vppid", "raw")
            ],
            batch_size=5000,
            ignore_conflicts=True,
        )

        
        bad_dt = StgDtInfo.objects.filter(vppid__isnull=True).count() + StgDtInfo.objects.filter(vppid="").count()
        self.stdout.write(f"  ⚠️ Skipping DtInfo rows with null/blank VPPID: {bad_dt}")


        # 4) DtInfo
        self.stdout.write("→ Loading DtInfo...")
        dt_rows = [
            DtInfo(
                vmpp_id=d.vppid,
                price=parse_decimal(d.price_raw),
                pay_catcd=raw_get(d, "PAY_CATCD"),
                dt=raw_get(d, "DT"),
            )
            for d in (
                StgDtInfo.objects
                .exclude(vppid__isnull=True)
                .exclude(vppid="")
                .only("vppid", "price_raw", "raw")
            )
        ]
        DtInfo.objects.bulk_create(dt_rows, batch_size=5000, ignore_conflicts=True)

        # 5) AMPP (includes legal_catcd; gtin populated later)
        self.stdout.write("→ Loading Ampp...")

        stg_ampp_qs = (
            StgAmppType.objects
            .exclude(appid__isnull=True).exclude(appid="")
            .exclude(vppid__isnull=True).exclude(vppid="")
            .exclude(apid__isnull=True).exclude(apid="")
            .filter(legal_catcd__in=["0001","0002","0003"])  # ✅ only meds
            .only("appid", "vppid", "apid", "raw", "legal_catcd")
        )

        # Optional: log how many rows you are skipping (useful while debugging)
        skipped = StgAmppType.objects.count() - stg_ampp_qs.count()
        if skipped:
            self.stdout.write(f"  ⚠️ Skipping AMPP rows with missing keys: {skipped}")

        ampp_rows = [
            Ampp(
                appid=a.appid,
                vmpp_id=a.vppid,
                amp_id=a.apid,
                nm=raw_get(a, "NM"),
                abbrevnm=raw_get(a, "ABBREVNM"),
                legal_catcd=a.legal_catcd,
            )
            for a in stg_ampp_qs
        ]

        Ampp.objects.bulk_create(ampp_rows, batch_size=5000, ignore_conflicts=True)


        # 6) Price

        bad_price = StgPriceInfoType.objects.filter(appid__isnull=True).count() + StgPriceInfoType.objects.filter(appid="").count()
        self.stdout.write(f"  ⚠️ Skipping Price rows with null/blank APPID: {bad_price}")
        
        self.stdout.write("→ Loading Price...")

        price_qs = (
            StgPriceInfoType.objects
            .exclude(appid__isnull=True).exclude(appid="")
            .only("appid", "price_raw", "pricedt")
        )

        # Optional: only load prices for AMPPs that exist in core (recommended)
        price_qs = price_qs.filter(appid__in=Ampp.objects.values_list("appid", flat=True))

        price_rows = [
            Price(ampp_id=p.appid, price=parse_decimal(p.price_raw), pricedt=p.pricedt)
            for p in price_qs
        ]

        Price.objects.bulk_create(price_rows, batch_size=5000, ignore_conflicts=True)

        # 7) Populate AMPP.gtin from staging GTIN (active rows only)
        self.stdout.write("→ Linking GTIN to Ampp (active only)...")
        gtin_rows = (
            StgGtin.objects
            .filter(enddt__isnull=True)
            .exclude(amppid__isnull=True)
            .exclude(gtin__isnull=True)
            .values("amppid", "gtin", "startdt")
        )

        best = {}
        for r in gtin_rows:
            k = r["amppid"]
            # choose latest startdt
            if k not in best:
                best[k] = r
            else:
                if (r["startdt"] or 0) > (best[k]["startdt"] or 0):
                    best[k] = r

        to_update = [Ampp(appid=appid, gtin=row["gtin"]) for appid, row in best.items()]
        if to_update:
            Ampp.objects.bulk_update(to_update, ["gtin"], batch_size=5000)

        self.stdout.write(self.style.SUCCESS("✅ Normalization complete."))
        self.stdout.write(
            f"Core counts: Supplier={Supplier.objects.count()}, Amp={Amp.objects.count()}, "
            f"Vmpp={Vmpp.objects.count()}, DtInfo={DtInfo.objects.count()}, "
            f"Ampp={Ampp.objects.count()}, Price={Price.objects.count()}"
        )

        # Quick GTIN coverage stat
        with_gtin = Ampp.objects.exclude(gtin__isnull=True).exclude(gtin="").count()
        total = Ampp.objects.count()
        pct = (with_gtin * 100 / total) if total else 0
        self.stdout.write(f"GTIN coverage: {with_gtin}/{total} ({pct:.2f}%)")
