from __future__ import annotations

from datetime import date
from celery import shared_task, chain
from django.core.management import call_command


# ----------------------------
# Helpers
# ----------------------------

def _current_month_str() -> str:
    return date.today().strftime("%Y-%m")


# ----------------------------
# Concessions (daily)
# ----------------------------

@shared_task
def run_concession_ingest():
    call_command("ingest_concessions")
    return "concession_ingestion_complete"


# ----------------------------
# Core dm+d pipeline (weekly)
# ----------------------------

@shared_task
def run_dmd_stage():
    call_command("import_dmd_xls", "/app/data", truncate=True)
    return "stage_complete"


@shared_task
def run_dmd_promote(_previous_result=None):
    call_command("promote_dmd")
    return "promote_complete"


@shared_task
def run_dmd_pipeline():
    return chain(
        run_dmd_stage.s(),
        run_dmd_promote.s(),
    ).apply_async()


# ----------------------------
# NEW: Monthly DT reporting pipeline
# ----------------------------

@shared_task
def run_dt_monthly_import(month: str | None = None):
    month = month or _current_month_str()

    call_command(
        "import_dtinfo_monthly",
        "/app/data/f_vmpp.xlsx",
        month=month,
        truncate_month=True,
    )

    return {"month": month, "status": "dt_monthly_import_complete"}


@shared_task
def run_dt_monthly_stage_build(previous_result=None, month: str | None = None):
    resolved_month = month

    if resolved_month is None and isinstance(previous_result, dict):
        resolved_month = previous_result.get("month")

    resolved_month = resolved_month or _current_month_str()

    call_command(
        "build_dt_monthly_price_stage",
        month=resolved_month,
        truncate_month=True,
    )

    return {"month": resolved_month, "status": "dt_monthly_stage_build_complete"}


@shared_task
def run_dt_monthly_promote(previous_result=None, month: str | None = None):
    resolved_month = month

    if resolved_month is None and isinstance(previous_result, dict):
        resolved_month = previous_result.get("month")

    resolved_month = resolved_month or _current_month_str()

    call_command("promote_dt_monthly_price")

    return {"month": resolved_month, "status": "dt_monthly_promote_complete"}


@shared_task
def run_dt_monthly_pipeline(month: str | None = None):
    month = month or _current_month_str()

    return chain(
        run_dt_monthly_import.s(month),
        run_dt_monthly_stage_build.s(),
        run_dt_monthly_promote.s(),
    ).apply_async()


# ----------------------------
# OPTIONAL: Full refresh (recommended)
# ----------------------------

@shared_task
def run_full_dmd_refresh(month: str | None = None):
    """
    Runs everything in correct order:
    1. Core dm+d refresh
    2. Monthly DT reporting refresh
    3. Concessions refresh
    """
    month = month or _current_month_str()

    return chain(
        run_dmd_stage.s(),
        run_dmd_promote.s(),
        run_dt_monthly_import.s(month),
        run_dt_monthly_stage_build.s(),
        run_dt_monthly_promote.s(),
        run_concession_ingest.s(),
    ).apply_async()