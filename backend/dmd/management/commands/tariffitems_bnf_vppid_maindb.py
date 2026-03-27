#management command to load BNF code and VPPID codes into maindb

# docker compose exec backend python manage.py tariffitems_bnf_vppid_maindb \--run-id c56bd0b5-aabf-478e-9a87-a92adf6340f2


import csv
from pathlib import Path

from django.core.management.base import BaseCommand
from django.db import transaction

from dmd.models.maindb import BnfPresentation, TariffItem2, Vmpp
from dmd.models.staging import TariffItemStaging
from dmd.utils.identifiers import normalise_vppid


class Command(BaseCommand):
    help = "Promote staged BNF->VPPID mappings into BnfPresentation + TariffItem2."

    def add_arguments(self, parser):
        parser.add_argument("--run-id", required=True)
        parser.add_argument("--keep-staging", action="store_true")

    def handle(self, *args, **opts):
        run_id = opts["run_id"]
        keep_staging = opts["keep_staging"]

        qs = TariffItemStaging.objects.filter(ingestion_run_id=run_id)
        total = qs.count()
        if total == 0:
            self.stdout.write(self.style.ERROR(f"No staging rows for run_id={run_id}"))
            return

        self.stdout.write(self.style.SUCCESS(f"Promoting run_id={run_id} staging_rows={total}"))

        # Collect missing (bnf_code, vmpp_id) rows for diagnostics
        missing = []  # [{"bnf_code":..., "vmpp_id_raw":..., "vmpp_id_norm":...}]

        with transaction.atomic():
            # 1) Create missing BNF rows
            bnfs = list(qs.values_list("bnf_code", flat=True).distinct())
            existing_bnfs = set(
                BnfPresentation.objects.filter(bnf_code__in=bnfs).values_list("bnf_code", flat=True)
            )
            to_create_bnf = [
                BnfPresentation(bnf_code=b, source="drug_tariff") for b in bnfs if b not in existing_bnfs
            ]
            if to_create_bnf:
                BnfPresentation.objects.bulk_create(to_create_bnf, batch_size=2000)

            bnf_map = {
                b.bnf_code: b for b in BnfPresentation.objects.filter(bnf_code__in=bnfs).only("bnf_code")
            }

            # 2) Resolve Vmpp objects once (NORMALISED)
            raw_ids = qs.values_list("vmpp_id", flat=True).distinct()
            vmpp_ids = {normalise_vppid(x) for x in raw_ids if x}  # set of normalised ids
            vmpp_map = {v.vppid: v for v in Vmpp.objects.filter(vppid__in=vmpp_ids).only("vppid")}

            # 3) Create bridge rows (ignore_conflicts due to unique constraint)
            bridge = []
            skipped_no_vmpp = 0

            for r in qs.iterator(chunk_size=5000):
                b = bnf_map.get(r.bnf_code)

                vppid_norm = normalise_vppid(r.vmpp_id)
                v = vmpp_map.get(vppid_norm)

                if not b or not v:
                    skipped_no_vmpp += 1
                    missing.append(
                        {
                            "bnf_code": r.bnf_code,
                            "vmpp_id_raw": str(r.vmpp_id),
                            "vmpp_id_norm": vppid_norm,
                        }
                    )
                    continue

                bridge.append(TariffItem2(bnf=b, vmpp=v, source="drug_tariff"))

            if bridge:
                TariffItem2.objects.bulk_create(bridge, batch_size=2000, ignore_conflicts=True)

        self.stdout.write(self.style.SUCCESS("Promotion complete."))
        if skipped_no_vmpp:
            self.stdout.write(self.style.WARNING(f"Skipped rows with missing Vmpp: {skipped_no_vmpp}"))

        # Write missing report (inside container)
        # Write missing report (inside container)
        if missing:
            out = Path(f"/tmp/missing_vmpp_{run_id}.csv")
            with out.open("w", newline="") as f:
                w = csv.DictWriter(f, fieldnames=["bnf_code", "vmpp_id_raw", "vmpp_id_norm"])
                w.writeheader()
                w.writerows(missing)
            self.stdout.write(self.style.WARNING(f"Wrote missing Vmpp rows: {len(missing)} -> {out}"))
            self.stdout.write(
                self.style.WARNING(
                    "Note: skipped mappings are excluded because their VPPIDs do not exist in our master Vmpp set "
                    "(likely filtered categories such as specials/appliances). "
                    f"See {out} for details."
        )
    )

        if not keep_staging:
            deleted, _ = qs.delete()
            self.stdout.write(self.style.SUCCESS(f"Cleared staging rows: {deleted}"))
        else:
            self.stdout.write(self.style.WARNING("keep-staging enabled: staging not cleared."))