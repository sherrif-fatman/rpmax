from datetime import date
from typing import Optional, Dict, Iterable

from dmd.models.maindb import DtConcession


def first_of_month(d: date) -> date:
    return date(d.year, d.month, 1)


def get_concession_price_pence(vppid: str, month: date) -> Optional[int]:
    m = first_of_month(month)
    price = (
        DtConcession.objects
        .filter(month=m, vmpp_id=str(vppid))
        .values_list("price", flat=True)
        .first()
    )
    return int(price) if price is not None else None


def get_concessions_map(vppids: Iterable[str], month: date) -> Dict[str, int]:
    m = first_of_month(month)
    vppids_list = [str(v) for v in vppids]

    qs = (
        DtConcession.objects
        .filter(month=m, vmpp_id__in=vppids_list)
        .values_list("vmpp_id", "price")
    )
    return {str(vppid): int(price) for vppid, price in qs}

