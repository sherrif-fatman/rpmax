from __future__ import annotations

from datetime import date, datetime
from django.db.models import Value
from django.db.models.functions import Replace

from profitability.queries.local_profitability import fetch_local_top20_profitability
from nhs_odp.models import OdpContractor
from nhs_odp.models import OdpEpdFact


def _normalise_postcode(postcode: str | None) -> str | None:
    if not postcode:
        return None
    cleaned = postcode.strip().upper().replace(" ", "")
    return cleaned or None


def resolve_postcode_to_contractor(postcode: str | None):
    if not postcode:
        return None

    qs = OdpContractor.objects.annotate(
        postcode_clean=Replace("postcode", Value(" "), Value(""))
    )

    contractor = (
        qs.filter(postcode_clean__iexact=postcode, is_active=True)
        .first()
    )

    if contractor:
        return contractor

    outward = postcode[:-3] if len(postcode) > 3 else postcode

    contractor = (
        qs.filter(postcode_clean__istartswith=outward, is_active=True)
        .first()
    )

    return contractor


def _get_latest_snapshot_month() -> str:
    latest = (
        OdpEpdFact.objects
        .order_by("-snapshot_month")
        .values_list("snapshot_month", flat=True)
        .first()
    )

    if latest:
        return latest.isoformat()

    # fallback (shouldn't really happen)
    today = date.today()
    return today.replace(day=1).isoformat()


def _normalise_month(month: str | None) -> str:
    """
    Return a canonical YYYY-MM-01 string.
    Defaults to latest available snapshot_month if missing/invalid.
    """
    if not month:
        return _get_latest_snapshot_month()

    raw = month.strip()
    if not raw:
        return _get_latest_snapshot_month()

    try:
        parsed = datetime.strptime(raw, "%Y-%m-%d").date()
        return parsed.replace(day=1).isoformat()
    except ValueError:
        return _get_latest_snapshot_month()

# ICB top 20 by quantity not locality yet
def get_local_top20_profitability(postcode: str | None, month: str | None):
    normalised_postcode = _normalise_postcode(postcode)
    normalised_month = _normalise_month(month)

    contractor = resolve_postcode_to_contractor(normalised_postcode)

    area = None
    if contractor and contractor.icb:
        area = {
            "type": "icb",
            "code": None,
            "name": contractor.icb.name,
            "contractor_code": contractor.ods_code,
            "contractor_name": contractor.name,
        }
    elif contractor:
        area = {
            "type": "contractor",
            "code": contractor.ods_code,
            "name": contractor.name,
        }

    items = fetch_local_top20_profitability(
        postcode=normalised_postcode,
        month=normalised_month,
        contractor=contractor,
    )

    return {
        "postcode": normalised_postcode,
        "month": normalised_month,
        "area": area,
        "items": items,
        "meta": {
            "count": len(items),
        },
    }

