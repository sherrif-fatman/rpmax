from decimal import Decimal
from datetime import date

from dmd.models import Vmpp
from profitability.services.candidate_builder import build_candidate_pack_inputs_for_vpid
from profitability.services.reimbursement import (
    evaluate_candidate_packs,
    select_best_candidate,
)


def evaluate_vppid_reimbursement(
    vppid: str,
    prescribed_qty,
    month: date,
    strategy: str = "most_likely",
):
    """
    Evaluate reimbursement starting from a VPPID.

    This bypasses SNOMED/mapping and directly tests:
    VMPP -> VPID -> candidate packs -> reimbursement -> selection
    """

    qty = Decimal(str(prescribed_qty))

    vmpp = Vmpp.objects.filter(vppid=vppid).first()

    if not vmpp:
        return {
            "error": f"VPPID {vppid} not found"
        }

    if not vmpp.vpid:
        return {
            "error": f"VPPID {vppid} has no VPID"
        }

    candidates = build_candidate_pack_inputs_for_vpid(
        vpid=vmpp.vpid,
        prescribed_qty=qty,
        month=month,
    )

    evaluations = evaluate_candidate_packs(candidates)
    selected = select_best_candidate(evaluations, strategy=strategy)

    return {
        "vppid": vppid,
        "vpid": vmpp.vpid,
        "prescribed_qty": qty,
        "evaluations": evaluations,
        "selection": selected,
    }