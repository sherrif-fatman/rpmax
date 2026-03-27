
from datetime import date
from typing import Optional, Dict, Iterable
from decimal import Decimal, InvalidOperation
import re
import uuid
import logging

import requests
from bs4 import BeautifulSoup
from django.db import transaction
from django.utils import timezone

from dmd.models.maindb import DtConcession, Vmpp
from dmd.models.staging import StgDtConcession

logger = logging.getLogger(__name__)


def first_of_month(d: date) -> date:
    return date(d.year, d.month, 1)


def get_concession_price_pence(vppid: str, month: date) -> Optional[int]:
    m = first_of_month(month)

    return (
        DtConcession.objects
        .filter(month=m, vmpp_id=str(vppid), is_active=True)
        .values_list("price_pence", flat=True)
        .first()
    )

    # return int((price * Decimal("100")).quantize(Decimal("1"))) if price is not None else None


def get_concessions_map(vppids: Iterable[str], month: date) -> Dict[str, int]:
    m = first_of_month(month)
    vppids_list = [str(v) for v in vppids]

    qs = (
        DtConcession.objects
        .filter(month=m, vmpp_id__in=vppids_list, is_active=True)
        .values_list("vmpp_id", "price_pence")
    )

    return {str(vppid): price_pence for vppid, price_pence in qs if price_pence is not None}

    return {
        str(vppid): int((price * Decimal("100")).quantize(Decimal("1")))
        for vppid, price in qs
    }


def deactivate_missing_concessions_for_month(month: date) -> dict:
    month = first_of_month(month)

    staged_vppids = set(
        StgDtConcession.objects
        .filter(month=month, match_status="matched")
        .exclude(matched_vppid__isnull=True)
        .values_list("matched_vppid", flat=True)
    )

    qs = DtConcession.objects.filter(month=month, is_active=True)

    if staged_vppids:
        updated = qs.exclude(vmpp_id__in=staged_vppids).update(is_active=False)
    else:
        updated = qs.update(is_active=False)

    return {
        "month": month,
        "deactivated": updated,
        "staged_matched_count": len(staged_vppids),
    }


def normalise_name(s: str) -> str:
    s = (s or "").lower().strip()

    # microgram normalisation
    s = s.replace("micrograms/ml", "mcg/ml")
    s = s.replace("microgram/ml", "mcg/ml")
    s = s.replace("micrograms/dose", "mcg/dose")
    s = s.replace("microgram/dose", "mcg/dose")
    s = s.replace("micrograms/unit dose", "mcg/unit dose")
    s = s.replace("microgram/unit dose", "mcg/unit dose")
    s = s.replace(" micrograms", " mcg")
    s = s.replace(" microgram", " mcg")
    s = s.replace("μg/ml", "mcg/ml")
    s = s.replace(" μg", " mcg")
    s = s.replace("μg", "mcg")

    # common wording cleanup
    s = s.replace(" cfc free", " cfc-free")
    s = s.replace(" unit dose ", " unit-dose ")
    s = s.replace(" preservative free", " preservative-free")

    # normalize slash spacing
    s = re.sub(r"\s*/\s*", "/", s)

    # normalize punctuation/spacing
    s = re.sub(r"[,;:]+", " ", s)
    s = re.sub(r"\s+", " ", s).strip()

    # remove trailing solid-dose pack unit
    s = re.sub(
        r"\s+(\d+(?:\.\d+)?)\s+(tablet|tablets|capsule|capsules|caplet|caplets|"
        r"sachet|sachets|ampoule|ampoules|vial|vials|pessary|pessaries|"
        r"suppository|suppositories|patch|patches|lozenge|lozenges|"
        r"pastille|pastilles|ovule|ovules)\s*$",
        r" \1",
        s,
    )

    # remove trailing liquid/weight unit
    s = re.sub(
        r"\s+(\d+(?:\.\d+)?)\s+(ml|g|gram|grams)\s*$",
        r" \1",
        s,
    )

    return s.strip()


NHSBSA_DT_UPDATES_URL = (
    "https://www.nhsbsa.nhs.uk/pharmacies-gp-practices-and-appliance-contractors/"
    "drug-tariff/drug-tariff-updates"
)

MONTH_HEADING_RE = re.compile(
    r"^(January|February|March|April|May|June|July|August|September|October|November|December)\s+\d{4}$",
    re.IGNORECASE,
)

ISSUED_RE = re.compile(
    r"\(issued\s+(\d{1,2})\s+"
    r"(January|February|March|April|May|June|July|August|September|October|November|December)"
    r"\)$",
    re.IGNORECASE,
)

PRICE_LINE_RE = re.compile(
    r"^(?P<description>.+?)\s+£(?P<price>\d+(?:\.\d{1,2})?)$"
)

STOP_PREFIXES = (
    "and not as printed in the",
)

MONTH_NAME_TO_NUM = {
    "january": 1,
    "february": 2,
    "march": 3,
    "april": 4,
    "may": 5,
    "june": 6,
    "july": 7,
    "august": 8,
    "september": 9,
    "october": 10,
    "november": 11,
    "december": 12,
}


def _clean_text(text: str) -> str:
    return re.sub(r"\s+", " ", (text or "")).strip()


def _parse_month_heading(text: str) -> date | None:
    text = _clean_text(text)
    if not MONTH_HEADING_RE.match(text):
        return None

    month_name, year_str = text.split()
    return date(int(year_str), MONTH_NAME_TO_NUM[month_name.lower()], 1)


def _parse_issued_date(block_heading: str, tariff_month: date) -> date | None:
    block_heading = _clean_text(block_heading)
    match = ISSUED_RE.search(block_heading)
    if not match:
        return None

    day_str, month_name = match.groups()
    return date(tariff_month.year, MONTH_NAME_TO_NUM[month_name.lower()], int(day_str))


def _parse_price_line(text: str) -> tuple[str, Decimal, int] | None:
    text = _clean_text(text)
    match = PRICE_LINE_RE.match(text)
    if not match:
        return None

    description = _clean_text(match.group("description"))
    price_str = match.group("price")

    try:
        price = Decimal(price_str).quantize(Decimal("0.01"))
    except InvalidOperation:
        return None

    price_pence = int((price * Decimal("100")).quantize(Decimal("1")))
    return description, price, price_pence


def _is_stop_line(text: str) -> bool:
    text = _clean_text(text).lower()
    return any(text.startswith(prefix) for prefix in STOP_PREFIXES)


def fetch_drug_tariff_updates_html(url: str = NHSBSA_DT_UPDATES_URL, timeout: int = 30) -> str:
    response = requests.get(
        url,
        timeout=timeout,
        headers={"User-Agent": "RPMax/1.0 concession importer"},
    )
    response.raise_for_status()
    return response.text


def extract_candidate_lines(html: str) -> list[str]:
    soup = BeautifulSoup(html, "html.parser")

    for tag in soup(["script", "style", "noscript"]):
        tag.decompose()

    text = soup.get_text("\n")
    lines = [_clean_text(line) for line in text.splitlines()]
    return [line for line in lines if line]


def parse_concession_rows(
    lines: list[str],
    source_url: str = NHSBSA_DT_UPDATES_URL,
    target_month: date | None = None,
) -> list[dict]:
    rows: list[dict] = []

    current_month: date | None = None
    current_month_heading: str | None = None
    current_block_heading: str | None = None
    current_published_date: date | None = None
    inside_relevant_block = False

    for line in lines:
        month_date = _parse_month_heading(line)
        if month_date:
            current_month = month_date
            current_month_heading = line
            current_block_heading = None
            current_published_date = None
            inside_relevant_block = False
            continue

        if line.startswith("Drug Tariff News - ") and "Part VIIIA reimbursement prices" in line:
            current_block_heading = line
            inside_relevant_block = True
            current_published_date = _parse_issued_date(line, current_month) if current_month else None
            continue

        if not inside_relevant_block or current_month is None:
            continue

        if target_month is not None and current_month != first_of_month(target_month):
            continue

        if _is_stop_line(line):
            inside_relevant_block = False
            continue

        parsed = _parse_price_line(line)
        if not parsed:
            continue

        description, price, price_pence = parsed

        rows.append(
            {
                "month": current_month,
                "published_date": current_published_date,
                "raw_description": description,
                "raw_price_text": f"£{price}",
                "price": price,
                "price_pence": price_pence,
                "source": "nhsbsa_web",
                "source_url": source_url,
                "raw_month_heading": current_month_heading,
                "raw_block_heading": current_block_heading,
            }
        )

    return rows


@transaction.atomic
def stage_concession_rows(rows: list[dict], scrape_run_id: str | None = None) -> dict:
    scrape_run_id = scrape_run_id or uuid.uuid4().hex

    created = 0
    updated = 0

    for row in rows:
        _, was_created = StgDtConcession.objects.update_or_create(
            month=row["month"],
            published_date=row["published_date"],
            raw_description=row["raw_description"],
            price_pence=row["price_pence"],
            defaults={
                "raw_price_text": row["raw_price_text"],
                "price": row["price"],
                "source": row["source"],
                "source_url": row["source_url"],
                "raw_month_heading": row["raw_month_heading"],
                "raw_block_heading": row["raw_block_heading"],
                "scrape_run_id": scrape_run_id,
                "match_status": "pending",
                "matched_vppid": None,
                "match_note": None,
                "promoted_at": None,
            },
        )
        if was_created:
            created += 1
        else:
            updated += 1

    return {
        "scrape_run_id": scrape_run_id,
        "created": created,
        "updated": updated,
        "total": created + updated,
    }


def scrape_and_stage_nhsbsa_concessions(
    url: str = NHSBSA_DT_UPDATES_URL,
    target_month: date | None = None,
) -> dict:
    html = fetch_drug_tariff_updates_html(url=url)
    lines = extract_candidate_lines(html)
    rows = parse_concession_rows(lines, source_url=url, target_month=target_month)
    result = stage_concession_rows(rows)
    result["parsed_rows"] = len(rows)
    result["target_month"] = first_of_month(target_month) if target_month else None
    return result


def match_staged_concessions(limit: int = 1000, target_month: date | None = None):
    vmpps = Vmpp.objects.all().values("vppid", "nm", "abbrevnm")

    lookup = {}
    for v in vmpps:
        for candidate in [v.get("nm"), v.get("abbrevnm")]:
            if not candidate:
                continue
            norm = normalise_name(candidate)
            if norm:
                lookup.setdefault(norm, []).append(v["vppid"])

    rows = StgDtConcession.objects.filter(match_status="pending")

    if target_month is not None:
        rows = rows.filter(month=first_of_month(target_month))

    rows = rows.order_by("id")[:limit]

    matched = 0
    unmatched = 0
    multiple = 0

    for row in rows:
        norm = normalise_name(row.raw_description)
        hits = lookup.get(norm, [])

        if len(hits) == 1:
            row.matched_vppid = hits[0]
            row.match_status = "matched"
            row.match_note = "Exact normalized match"
            matched += 1
            row.save(update_fields=["matched_vppid", "match_status", "match_note"])
        elif len(hits) > 1:
            row.match_status = "multiple"
            row.match_note = f"Multiple matches: {hits[:5]}"
            multiple += 1
            row.save(update_fields=["match_status", "match_note"])
        else:
            row.match_status = "unmatched"
            row.match_note = f"No exact match for normalized value: {norm}"
            unmatched += 1
            row.save(update_fields=["match_status", "match_note"])

    return {
        "matched": matched,
        "multiple": multiple,
        "unmatched": unmatched,
        "total": matched + multiple + unmatched,
    }


@transaction.atomic
def promote_staged_concessions(limit: int = 1000, target_month: date | None = None) -> dict:
    rows = (
        StgDtConcession.objects
        .filter(match_status="matched", promoted_at__isnull=True)
        .exclude(matched_vppid__isnull=True)
        .exclude(price__isnull=True)
    )

    if target_month is not None:
        rows = rows.filter(month=first_of_month(target_month))

    rows = rows.order_by("id")[:limit]

    created = 0
    updated = 0
    promoted = 0
    now = timezone.now()

    for row in rows:
        vmpp = Vmpp.objects.get(vppid=row.matched_vppid)

        _, was_created = DtConcession.objects.update_or_create(
            vmpp=vmpp,
            month=row.month,
            defaults={
                "price": row.price,
                "price_pence": row.price_pence,
                "source": row.source,
                "published_date": row.published_date,
                "is_active": True,
            }
        )

        if was_created:
            created += 1
        else:
            updated += 1

        row.promoted_at = now
        row.save(update_fields=["promoted_at"])
        promoted += 1

    return {
        "created": created,
        "updated": updated,
        "promoted": promoted,
        "total": promoted,
    }