#ingests data direct from NHSBSA
#docker compose exec backend python manage.py op_stage --org-type icb --months 24 --codes 0212000AAAAABAB --sleep 0.25 ** test command small ingestion **

import csv
import io
import uuid
import zipfile
import datetime as dt
from decimal import Decimal
from collections import defaultdict
from typing import Any, Dict, Iterable, List, Tuple

import requests
from django.core.management.base import BaseCommand, CommandError

from dmd.models.maindb import TariffItem
from dmd.models.staging import OpPrescribingMonthlyStaging


CKAN_BASE = "https://opendata.nhsbsa.net/api/3/action"
RESOURCE_SHOW = f"{CKAN_BASE}/resource_show"


def month_start_from_yyyymm(yyyymm: str) -> dt.date:
    if len(yyyymm) != 6 or not yyyymm.isdigit():
        raise ValueError("YYYYMM must be 6 digits (e.g. 202506)")
    return dt.date(int(yyyymm[:4]), int(yyyymm[4:6]), 1)


def to_int(v: Any) -> int:
    if v is None or v == "":
        return 0
    return int(Decimal(str(v)))


def to_float(v: Any) -> float:
    if v is None or v == "":
        return 0.0
    return float(Decimal(str(v)))


def gbp_to_pence(v: Any) -> int:
    if v is None or v == "":
        return 0
    d = Decimal(str(v))
    return int((d * 100).quantize(Decimal("1")))


class Command(BaseCommand):
    help = (
        "Stage NHSBSA EPD monthly data into OpPrescribingMonthlyStaging by downloading the ZIP, "
        "filtering to TariffItem BNF codes, aggregating by ICB_CODE+BNF_CODE, and writing staging rows."
    )

    def add_arguments(self, parser):
        parser.add_argument("--resource-id", required=True, help="CKAN resource id for EPD_YYYYMM (e.g. 07442...)")
        parser.add_argument("--year-month", required=True, help="YYYYMM e.g. 202506")

        parser.add_argument("--run-id", default="", help="Optional run id (UUID). If omitted, generated.")
        parser.add_argument("--truncate-run", action="store_true", help="Delete staging rows for this run id first.")

        parser.add_argument("--org-type", default="icb", help="Value stored in org_type (default: icb)")
        parser.add_argument("--include-unidentified", action="store_true", help="Include UNIDENTIFIED rows (default: false)")

        parser.add_argument("--limit-codes", type=int, default=0, help="For testing: limit TariffItem BNF set size")
        parser.add_argument("--codes", default="", help="Optional comma-separated BNF codes to ingest (overrides TariffItem set)")

        parser.add_argument("--timeout", type=int, default=60, help="HTTP timeout seconds (default 60)")
        parser.add_argument("--batch-size", type=int, default=5000, help="bulk_create batch size (default 5000)")

        parser.add_argument("--keep-zip", action="store_true", help="Keep downloaded ZIP in /tmp (default: delete)")

    def handle(self, *args, **opts):
        resource_id: str = opts["resource_id"].strip()
        yyyymm: str = opts["year_month"].strip()
        org_type: str = (opts["org_type"] or "icb").strip()
        include_unidentified: bool = bool(opts["include_unidentified"])
        timeout: int = int(opts["timeout"])
        batch_size: int = int(opts["batch_size"])
        keep_zip: bool = bool(opts["keep_zip"])

        run_id = opts["run_id"].strip() or str(uuid.uuid4())
        month = month_start_from_yyyymm(yyyymm)

        self.stdout.write(self.style.SUCCESS(
            f"EPD stage starting | run_id={run_id} | resource_id={resource_id} | month={month} | org_type={org_type}"
        ))

        if opts["truncate_run"]:
            deleted, _ = OpPrescribingMonthlyStaging.objects.filter(ingestion_run_id=run_id).delete()
            self.stdout.write(f"Truncated staging for run_id={run_id}: deleted={deleted}")

        # Build BNF filter set
        if opts["codes"].strip():
            bnf_set = {c.strip() for c in opts["codes"].split(",") if c.strip()}
            self.stdout.write(f"Using explicit --codes set: {len(bnf_set)}")
        else:
            qs = TariffItem.objects.values_list("bnf_code", flat=True).order_by("bnf_code")
            if opts["limit_codes"] and int(opts["limit_codes"]) > 0:
                qs = qs[: int(opts["limit_codes"])]
            bnf_set = set(qs)
            self.stdout.write(f"Using TariffItem BNF set: {len(bnf_set)}")

        if not bnf_set:
            raise CommandError("BNF filter set is empty. Check TariffItem or --codes input.")

        # Fetch zip_url
        zip_url = self.get_zip_url(resource_id, timeout=timeout)
        if not zip_url:
            raise CommandError("No zip_url found for this resource (resource_show returned empty zip_url).")

        # Download ZIP
        zip_path = f"/tmp/EPD_{yyyymm}_{run_id}.zip"
        self.download_zip(zip_url, zip_path, timeout=timeout)

        # Stream & aggregate
        # key: (icb_code, bnf_code) -> [items_sum, qty_sum, cost_pence_sum, icb_name]
        agg: Dict[Tuple[str, str], List[Any]] = defaultdict(lambda: [0, 0.0, 0, ""])

        counts = {
            "rows_total": 0,
            "rows_kept": 0,
            "rows_skipped_bnf": 0,
            "rows_skipped_unid": 0,
            "missing_icb": 0,
            "missing_bnf": 0,
        }

        required_cols = {"ICB_CODE", "ICB_NAME", "BNF_CODE", "ITEMS", "TOTAL_QUANTITY", "ACTUAL_COST", "UNIDENTIFIED"}

        with zipfile.ZipFile(zip_path, "r") as zf:
            csv_name = self.find_csv_in_zip(zf)
            self.stdout.write(f"ZIP contains CSV: {csv_name}")

            with zf.open(csv_name, "r") as f:
                text = io.TextIOWrapper(f, encoding="utf-8", newline="")
                reader = csv.DictReader(text)

                fieldnames = set(reader.fieldnames or [])
                missing = required_cols - fieldnames
                if missing:
                    raise CommandError(f"CSV missing required columns: {sorted(missing)}")

                for row in reader:
                    counts["rows_total"] += 1

                    # Skip unidentified unless explicitly included
                    unid = (row.get("UNIDENTIFIED") or "").strip().upper()
                    # Treat only Y/YES/TRUE/1 as unidentified. N/blank means identified.
                    if unid in ("Y", "YES", "TRUE", "1"):
                        counts["rows_skipped_unid"] += 1
                        continue

                    bnf_code = (row.get("BNF_CODE") or "").strip()
                    if not bnf_code:
                        counts["missing_bnf"] += 1
                        continue

                    if bnf_code not in bnf_set:
                        counts["rows_skipped_bnf"] += 1
                        continue

                    icb_code = (row.get("ICB_CODE") or "").strip()
                    icb_name = (row.get("ICB_NAME") or "").strip()

                    if not icb_code:
                        counts["missing_icb"] += 1
                        # keep it anyway? usually better to drop; but we can drop to avoid junk org_code
                        continue

                    items = to_int(row.get("ITEMS"))
                    qty = to_float(row.get("TOTAL_QUANTITY"))
                    cost_pence = gbp_to_pence(row.get("ACTUAL_COST"))

                    key = (icb_code, bnf_code)
                    bucket = agg[key]
                    bucket[0] += items
                    bucket[1] += qty
                    bucket[2] += cost_pence
                    if not bucket[3] and icb_name:
                        bucket[3] = icb_name

                    counts["rows_kept"] += 1

                    # progress heartbeat (tune as needed)
                    if counts["rows_total"] % 2_000_000 == 0:
                        self.stdout.write(
                            f"Processed rows={counts['rows_total']:,} kept={counts['rows_kept']:,} agg_keys={len(agg):,}"
                        )

        self.stdout.write(self.style.SUCCESS(
            "Parsed CSV | "
            f"rows_total={counts['rows_total']:,} "
            f"kept={counts['rows_kept']:,} "
            f"skipped_bnf={counts['rows_skipped_bnf']:,} "
            f"skipped_unid={counts['rows_skipped_unid']:,} "
            f"missing_bnf={counts['missing_bnf']:,} "
            f"missing_icb={counts['missing_icb']:,} "
            f"agg_keys={len(agg):,}"
        ))

        # Write staging rows
        self.bulk_write_staging(
            run_id=run_id,
            month=month,
            org_type=org_type,
            agg=agg,
            batch_size=batch_size,
        )

        # Cleanup ZIP unless asked to keep
        if not keep_zip:
            try:
                import os
                os.remove(zip_path)
            except Exception:
                pass

        self.stdout.write(self.style.SUCCESS(f"Staging complete. run_id={run_id}"))

    def get_zip_url(self, resource_id: str, timeout: int) -> str:
        r = requests.get(RESOURCE_SHOW, params={"id": resource_id}, timeout=timeout)
        r.raise_for_status()
        data = r.json()
        if not data.get("success"):
            raise CommandError(f"resource_show failed: {data}")
        res = data.get("result") or {}
        return (res.get("zip_url") or "").strip()

    def download_zip(self, url: str, out_path: str, timeout: int) -> None:
        self.stdout.write(f"Downloading ZIP -> {out_path}")
        with requests.get(url, stream=True, timeout=timeout) as r:
            r.raise_for_status()
            with open(out_path, "wb") as f:
                for chunk in r.iter_content(chunk_size=1024 * 1024):
                    if chunk:
                        f.write(chunk)
        self.stdout.write(self.style.SUCCESS("ZIP download complete."))

    def find_csv_in_zip(self, zf: zipfile.ZipFile) -> str:
        names = [n for n in zf.namelist() if n.lower().endswith(".csv")]
        if not names:
            raise CommandError("No .csv file found inside ZIP.")
        # usually one file
        return names[0]

    def bulk_write_staging(
        self,
        run_id: str,
        month: dt.date,
        org_type: str,
        agg: Dict[Tuple[str, str], List[Any]],
        batch_size: int,
    ) -> None:
        objs: List[OpPrescribingMonthlyStaging] = []

        for (icb_code, bnf_code), (items, qty, cost_pence, icb_name) in agg.items():
            objs.append(
                OpPrescribingMonthlyStaging(
                    ingestion_run_id=run_id,
                    bnf_code=bnf_code,
                    org_type=org_type,      # "icb"
                    org_code=icb_code,      # ICB_CODE
                    month=month,
                    items=int(items),
                    quantity=float(qty),
                    actual_cost_pence=int(cost_pence),
                    row_name=str(icb_name or ""),
                )
            )

        total = len(objs)
        if total == 0:
            self.stdout.write(self.style.WARNING("No staging rows to write (aggregation empty)."))
            return

        self.stdout.write(f"Writing staging rows: {total:,} (batch_size={batch_size})")

        for i in range(0, total, batch_size):
            OpPrescribingMonthlyStaging.objects.bulk_create(objs[i:i + batch_size], batch_size=batch_size)
            self.stdout.write(f"Inserted {min(i + batch_size, total):,}/{total:,}")
