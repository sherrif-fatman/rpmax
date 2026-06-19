from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Optional

from dmd.models import Ampp, DtConcession, DtMonthlyPrice, Vmpp
from profitability.services.reimbursement import CandidatePackInput


def build_candidate_pack_inputs_for_vpid(
    vpid: str,
    prescribed_qty,
    month: date,
) -> list[CandidatePackInput]:
    """
    Build candidate pack inputs for a single VPID.

    For each VMPP linked to the VPID:
    - attach pack size from Vmpp.pack_size
    - prefer active DtConcession.price_pence
    - else use DtMonthlyPrice.concession_price_pence if present
    - else use DtMonthlyPrice.dt_price_pence
    - attach linked AMPP special container code if available

    Returns one CandidatePackInput per VMPP/AMPP combination.
    If no AMPP exists for a VMPP, returns a fallback candidate with appid=None.
    """
    qty = Decimal(str(prescribed_qty))
    candidates: list[CandidatePackInput] = []

    vmpps = list(
        Vmpp.objects
        .filter(vpid=vpid)
        .only("vppid", "vpid", "pack_size")
    )

    if not vmpps:
        return candidates

    vppids = [vmpp.vppid for vmpp in vmpps]

    dt_monthly_map = {
        row.vmpp_id: row
        for row in DtMonthlyPrice.objects.filter(month=month, vmpp_id__in=vppids)
    }

    concession_map = {
        row.vmpp_id: row
        for row in DtConcession.objects.filter(month=month, vmpp_id__in=vppids, is_active=True)
    }

    ampps_by_vmpp: dict[str, list[Ampp]] = {}
    for ampp in (
        Ampp.objects
        .filter(vmpp_id__in=vppids)
        .only("appid", "vmpp", "spec_contcd")
    ):
        ampps_by_vmpp.setdefault(ampp.vmpp_id, []).append(ampp)

    for vmpp in vmpps:
        pack_price_pence: Optional[Decimal] = None
        pricing_basis = "dt"

        concession = concession_map.get(vmpp.vppid)
        dt_monthly = dt_monthly_map.get(vmpp.vppid)

        if concession and concession.price_pence is not None:
            pack_price_pence = Decimal(str(concession.price_pence))
            pricing_basis = "concession"
        elif dt_monthly and dt_monthly.concession_price_pence is not None:
            pack_price_pence = Decimal(str(dt_monthly.concession_price_pence))
            pricing_basis = "concession"
        elif dt_monthly and dt_monthly.dt_price_pence is not None:
            pack_price_pence = Decimal(str(dt_monthly.dt_price_pence))
            pricing_basis = "dt"

        related_ampps = ampps_by_vmpp.get(vmpp.vppid, [])

        if related_ampps:
            for ampp in related_ampps:
                candidates.append(
                    CandidatePackInput(
                        vppid=vmpp.vppid,
                        appid=ampp.appid,
                        prescribed_qty=qty,
                        pack_size=vmpp.pack_size,
                        pack_price_pence=pack_price_pence,
                        spec_contcd=ampp.spec_contcd,
                        pricing_basis=pricing_basis,
                    )
                )
        else:
            candidates.append(
                CandidatePackInput(
                    vppid=vmpp.vppid,
                    appid=None,
                    prescribed_qty=qty,
                    pack_size=vmpp.pack_size,
                    pack_price_pence=pack_price_pence,
                    spec_contcd=None,
                    pricing_basis=pricing_basis,
                )
            )

    return candidates