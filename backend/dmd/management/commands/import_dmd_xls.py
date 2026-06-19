#docker compose exec backend python manage.py promote_dmd.py

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, Iterable, Optional

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from openpyxl import load_workbook
from decimal import Decimal, InvalidOperation

from dmd.models import (
    StgDtInfo,
    StgVmpp,
    StgAmppType,
    StgPriceInfoType,
    StgAmpType,
    StgSupplier,
    StgGtin,
    StgReimbInfoType,
)

def _to_decimal(v: Any):
    if v is None:
        return None
    s = str(v).strip()
    if not s:
        return None
    try:
        return Decimal(s)
    except (InvalidOperation, ValueError, TypeError):
        return None

# Sheet name -> (Model, key extraction mapping)
# We use the *exact* column names you confirmed in your earlier analysis.
SHEET_MAP = {
    "DtInfo": (StgDtInfo, {"vppid": "VPPID", "price_raw": "PRICE"}),
    "VMPP": (StgVmpp, {"vppid": "VPPID", "vpid": "VPID", "qtval": "QTVAL"}),
    "AmppType": (StgAmppType, {"appid": "APPID", "vppid": "VPPID", "apid": "APID", "legal_catcd": "LEGAL_CATCD"}),
    "PriceInfoType": (StgPriceInfoType, {"appid": "APPID", "price_raw": "PRICE", "pricedt": "PRICEDT"}),
    "AmpType": (StgAmpType, {"apid": "APID", "suppcd": "SUPPCD"}),
    "Supplier": (StgSupplier, {"cd": "CD", "desc": "DESC"}),
    "GTIN": (StgGtin, {"amppid": "AMPPID", "gtin": "GTIN", "startdt": "STARTDT", "enddt": "ENDDT"}),
    "ReimbInfoType": (StgReimbInfoType, {"appid": "APPID", "spec_contcd": "SPEC_CONTCD"}),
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


class Command(BaseCommand):
    help = "Import DMD XLSX files into staging tables (stg_*). Accepts a directory or single xlsx."

    def add_arguments(self, parser):
        parser.add_argument(
            "path",
            type=str,
            help="Path (inside container) to a directory of .xlsx files OR a single .xlsx file",
        )
        parser.add_argument("--truncate", action="store_true", help="Delete all staging rows before importing")
        parser.add_argument("--chunk", type=int, default=5000, help="Bulk insert batch size (default 5000)")

    
    def handle(self, *args, **opts):
        p = Path(opts["path"])
        truncate: bool = opts["truncate"]
        chunk: int = opts["chunk"]

        if not p.exists():
            raise CommandError(f"Path not found: {p} (must exist inside the backend container)")

        if truncate:
            self._truncate_all()

        xlsx_files = self._resolve_xlsx_files(p)
        if not xlsx_files:
            raise CommandError(f"No .xlsx files found at: {p}")

        imported_any = False

        for xlsx in xlsx_files:
            self.stdout.write(f"\n📦 Reading workbook: {xlsx.name}")
            try:
                wb = load_workbook(filename=str(xlsx), read_only=True, data_only=True)
            except Exception as e:
                raise CommandError(f"Failed to open {xlsx.name}: {e}")

            for sheet_name in wb.sheetnames:
                if sheet_name not in SHEET_MAP:
                    continue

                model, field_map = SHEET_MAP[sheet_name]
                self._import_sheet(
                    wb=wb,
                    xlsx=xlsx,
                    sheet_name=sheet_name,
                    model=model,
                    field_map=field_map,
                    chunk=chunk,
                )
                imported_any = True

        if not imported_any:
            raise CommandError(
                "No relevant sheets found in any workbook. Expected one of: " + ", ".join(SHEET_MAP.keys())
            )

        self.stdout.write(self.style.SUCCESS("\n✅ Import complete. Running validation..."))
        self._validate_chain()

    def _resolve_xlsx_files(self, p: Path) -> list[Path]:
        if p.is_file():
            return [p] if p.suffix.lower() == ".xlsx" else []
        return sorted([f for f in p.iterdir() if f.is_file() and f.suffix.lower() == ".xlsx"])

    def _truncate_all(self) -> None:
        # wipe staging tables so reruns are deterministic
        StgDtInfo.objects.all().delete()
        StgVmpp.objects.all().delete()
        StgAmppType.objects.all().delete()
        StgPriceInfoType.objects.all().delete()
        StgAmpType.objects.all().delete()
        StgSupplier.objects.all().delete()
        StgGtin.objects.all().delete()
        StgReimbInfoType.objects.all().delete()
        self.stdout.write(self.style.WARNING("🧹 Truncated staging tables."))

    def _import_sheet(
        self,
        wb,
        xlsx: Path,
        sheet_name: str,
        model,
        field_map: Dict[str, str],
        chunk: int,
    ) -> None:
        ws = wb[sheet_name]
        rows = ws.iter_rows(values_only=True)

        try:
            header_row = next(rows)
        except StopIteration:
            self.stdout.write(self.style.WARNING(f"  ⚠️ {sheet_name}: empty sheet"))
            return

        headers = [_norm_header(h) for h in header_row]
        self.stdout.write(f"  🧾 {sheet_name} headers: {headers}")
        idx_map = _header_index(headers)

        # Ensure required columns exist
        missing = []
        col_idx: Dict[str, int] = {}

        for model_field, col_name in field_map.items():
            i = idx_map.get(col_name.lower())
            if i is None:
                missing.append(col_name)
            else:
                col_idx[model_field] = i

        if missing:
            self.stdout.write(
                self.style.WARNING(f"  ⚠️ {sheet_name}: missing required columns {missing}. Skipping this sheet.")
            )
            return  # stop importing this sheet entirely

        to_create = []
        row_num = 1  # header is row 1 in Excel

        for row in rows:
            row_num += 1

            raw: Dict[str, Any] = {}
            for i in range(min(len(headers), len(row))):
                raw[headers[i]] = row[i]

            kwargs: Dict[str, Any] = {
                "source_file": xlsx.name,
                "sheet_name": sheet_name,
                "row_num": row_num,
                "raw": raw,
            }

            # Extract mapped fields (if present)
            for model_field, i in col_idx.items():
                val = row[i] if i < len(row) else None

                if model_field in ("legal_catcd", "spec_contcd"):
                    s = _to_str(val)
                    kwargs[model_field] = s.zfill(4) if s else None

                elif model_field == "qtval":
                    kwargs[model_field] = _to_decimal(val)

                elif model_field in (
                    "vppid", "vpid", "appid", "apid", "suppcd", "cd", "desc",
                    "price_raw", "amppid", "gtin"
                ):
                    kwargs[model_field] = _to_str(val)

                else:
                    kwargs[model_field] = val

            to_create.append(model(**kwargs))

            if len(to_create) >= chunk:
                model.objects.bulk_create(to_create, batch_size=chunk)
                to_create.clear()

        if to_create:
            model.objects.bulk_create(to_create, batch_size=chunk)

        self.stdout.write(self.style.SUCCESS(f"  ✅ Imported sheet '{sheet_name}' -> {model._meta.db_table}"))

    def _validate_chain(self) -> None:
        # Counts
        counts = {
            "DtInfo": StgDtInfo.objects.count(),
            "VMPP": StgVmpp.objects.count(),
            "AmppType": StgAmppType.objects.count(),
            "PriceInfoType": StgPriceInfoType.objects.count(),
            "AmpType": StgAmpType.objects.count(),
            "Supplier": StgSupplier.objects.count(),
            "GTIN": StgGtin.objects.count(),
            "ReimbInfoType": StgReimbInfoType.objects.count(),
        }
        self.stdout.write(f"\nRow counts: {counts}")

        # Orphans for your join path
        dtinfo_vpp_orphans = StgDtInfo.objects.exclude(vppid__isnull=True).exclude(
            vppid__in=StgVmpp.objects.values_list("vppid", flat=True)
        ).count()

        ampp_vpp_orphans = StgAmppType.objects.exclude(vppid__isnull=True).exclude(
            vppid__in=StgVmpp.objects.values_list("vppid", flat=True)
        ).count()

        price_app_orphans = StgPriceInfoType.objects.exclude(appid__isnull=True).exclude(
            appid__in=StgAmppType.objects.values_list("appid", flat=True)
        ).count()

        amp_apid_orphans = StgAmpType.objects.exclude(apid__isnull=True).exclude(
            apid__in=StgAmppType.objects.values_list("apid", flat=True)
        ).count()

        supplier_orphans = StgAmpType.objects.exclude(suppcd__isnull=True).exclude(
            suppcd__in=StgSupplier.objects.values_list("cd", flat=True)
        ).count()

        gtin_ampp_orphans = StgGtin.objects.exclude(amppid__isnull=True).exclude(
            amppid__in=StgAmppType.objects.values_list("appid", flat=True)
        ).count()

        self.stdout.write("\nOrphan counts (join health):")
        self.stdout.write(f"  DtInfo.VPPID not in VMPP.VPPID: {dtinfo_vpp_orphans}")
        self.stdout.write(f"  AmppType.VPPID not in VMPP.VPPID: {ampp_vpp_orphans}")
        self.stdout.write(f"  PriceInfoType.APPID not in AmppType.APPID: {price_app_orphans}")
        self.stdout.write(f"  AmpType.APID not in AmppType.APID: {amp_apid_orphans}")
        self.stdout.write(f"  AmpType.SUPPCD not in Supplier.CD: {supplier_orphans}")
        self.stdout.write(f"  GTIN.AMPPID not in AmppType.APPID: {gtin_ampp_orphans}")

        # Null rates for key fields
        def null_rate(model, field: str) -> float:
            total = model.objects.count()
            if total == 0:
                return 0.0
            nulls = model.objects.filter(**{f"{field}__isnull": True}).count()
            return nulls / total

        self.stdout.write("\nNull rates (key coverage):")
        self.stdout.write(f"  DtInfo.vppid: {null_rate(StgDtInfo, 'vppid'):.2%}")
        self.stdout.write(f"  VMPP.vppid: {null_rate(StgVmpp, 'vppid'):.2%}")
        self.stdout.write(f"  AmppType.appid: {null_rate(StgAmppType, 'appid'):.2%}")
        self.stdout.write(f"  AmppType.vppid: {null_rate(StgAmppType, 'vppid'):.2%}")
        self.stdout.write(f"  AmppType.apid: {null_rate(StgAmppType, 'apid'):.2%}")
        self.stdout.write(f"  PriceInfoType.appid: {null_rate(StgPriceInfoType, 'appid'):.2%}")
        self.stdout.write(f"  AmpType.apid: {null_rate(StgAmpType, 'apid'):.2%}")
        self.stdout.write(f"  AmpType.suppcd: {null_rate(StgAmpType, 'suppcd'):.2%}")
        self.stdout.write(f"  Supplier.cd: {null_rate(StgSupplier, 'cd'):.2%}")
        self.stdout.write(f"  GTIN.amppid: {null_rate(StgGtin, 'amppid'):.2%}")
        self.stdout.write(f"  GTIN.gtin: {null_rate(StgGtin, 'gtin'):.2%}")


        

