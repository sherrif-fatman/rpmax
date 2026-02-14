from __future__ import annotations

from decimal import Decimal, InvalidOperation
from typing import Optional

from django.core.management.base import BaseCommand
from django.db import transaction

from dmd.models import (
    # staging
    StgSupplier, StgAmpType, StgVmpp, StgDtInfo, StgAmppType, StgPriceInfoType,
    # normalized
    Supplier, Amp, Vmpp, DtInfo, Ampp, Price
)

#Helpers
def raw_get(stg_obj, key: str):
    # safe accessor for raw JSON
    if not stg_obj or not getattr(stg_obj, "raw", None):
        return None
    return stg_obj.raw.get(key)


def parse_decimal(v: Optional[str]) -> Optional[Decimal]:
    if v is None:
        return None
    s = str(v).strip()
    if not s:
        return None
    # common cleanup: commas, currency symbols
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
            self.stdout.write("🧹 Truncating normalized tables...")
            Price.objects.all().delete()
            DtInfo.objects.all().delete()
            Ampp.objects.all().delete()
            Amp.objects.all().delete()
            Supplier.objects.all().delete()
            Vmpp.objects.all().delete()

        # 1) Supplier
        self.stdout.write("→ Loading Supplier...")
        Supplier.objects.bulk_create(
            [
                Supplier(cd=s.cd, desc=s.desc)
                for s in StgSupplier.objects.all().only("cd", "desc")
            ],
            batch_size=5000,
            ignore_conflicts=True,
        )

        # 2) AMP
        self.stdout.write("→ Loading Amp...")
        amps = []
        # join supplier must exist (and you validated it does)
        for a in StgAmpType.objects.all().only("apid", "suppcd"):
            amps.append(Amp(apid=a.apid, supplier_id=a.suppcd))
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

        # 4) DtInfo (optional subset)
        self.stdout.write("→ Loading DtInfo...")
        dt_rows = []
        for d in StgDtInfo.objects.all().only("vppid", "price_raw", "raw"):
            dt_rows.append(
             DtInfo(
            vmpp_id=d.vppid,
            price=parse_decimal(d.price_raw),
            pay_catcd=raw_get(d, "PAY_CATCD"),
            dt=raw_get(d, "DT"),
            )
        )
        DtInfo.objects.bulk_create(dt_rows, batch_size=5000, ignore_conflicts=True)

        # 5) AMPP
        self.stdout.write("→ Loading Ampp...")
        ampp_rows = []
        for a in StgAmppType.objects.all().only("appid", "vppid", "apid", "raw"):
            ampp_rows.append(
                Ampp(
                    appid=a.appid,
                    vmpp_id=a.vppid,
                    amp_id=a.apid,
                    nm=raw_get(a, "NM"),
                    abbrevnm=raw_get(a, "ABBREVNM"),
                )
            )
        Ampp.objects.bulk_create(ampp_rows, batch_size=5000, ignore_conflicts=True)

        # 6) Price (1:1 with AMPP)
        self.stdout.write("→ Loading Price...")
        price_rows = []
        for p in StgPriceInfoType.objects.all().only("appid", "price_raw", "pricedt"):
            price_rows.append(
                Price(ampp_id=p.appid, price=parse_decimal(p.price_raw), pricedt=p.pricedt)
            )
        Price.objects.bulk_create(price_rows, batch_size=5000, ignore_conflicts=True)

        self.stdout.write(self.style.SUCCESS("✅ Normalization complete."))
        self.stdout.write(
            f"Core counts: Supplier={Supplier.objects.count()}, Amp={Amp.objects.count()}, "
            f"Vmpp={Vmpp.objects.count()}, DtInfo={DtInfo.objects.count()}, "
            f"Ampp={Ampp.objects.count()}, Price={Price.objects.count()}"
        )
