from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Optional

from dmd.models import Ampp, Vmpp
from nhs_odp.models import BnfSnomedMapping, OdpEpdFact
from profitability.services.candidate_builder import build_candidate_pack_inputs_for_vpid
from profitability.services.reimbursement import (
    CandidateSelectionResult,
    evaluate_candidate_packs,
    select_best_candidate,
)


def _mapping_has_target(mapping: BnfSnomedMapping) -> bool:
    return any([
        bool(mapping.vmp_id),
        bool(mapping.amp_id),
        bool(mapping.vmpp_id),
        bool(mapping.ampp_id),
    ])


def _mapping_priority(mapping: BnfSnomedMapping) -> tuple[int, int]:
    """
    Lower is better.

    Prefer direct pack mappings over broader presentation mappings:
    ampp_id -> vmpp_id -> amp_id -> vmp_id

    Prefer PACK over PRESENTATION where possible.
    """
    if mapping.ampp_id:
        target_rank = 0
    elif mapping.vmpp_id:
        target_rank = 1
    elif mapping.amp_id:
        target_rank = 2
    elif mapping.vmp_id:
        target_rank = 3
    else:
        target_rank = 99

    product_level_rank = 0 if mapping.product_level == "PACK" else 1
    return (target_rank, product_level_rank)


def _get_best_mapping_for_snomed(snomed_code: str) -> Optional[BnfSnomedMapping]:
    mappings = [
        m
        for m in (
            BnfSnomedMapping.objects
            .filter(snomed_code=snomed_code)
            .exclude(snomed_code="")
            .order_by("id")
        )
        if _mapping_has_target(m)
    ]

    if not mappings:
        return None

    return min(mappings, key=_mapping_priority)


@dataclass(frozen=True)
class EpdReimbursementResult:
    epd_id: int
    snapshot_month: date
    bnf_presentation_code: str
    snomed_code: str
    quantity: Optional[Decimal]
    mapping_found: bool
    mapping_entity_type: Optional[str]
    mapping_product_level: Optional[str]
    selected_result: CandidateSelectionResult


def evaluate_epd_fact_reimbursement(
    epd_fact: OdpEpdFact,
    strategy: str = "most_likely",
) -> EpdReimbursementResult:
    """
    Evaluate reimbursement candidates for a single EPD fact row.

    Resolution order:
    1. Use explicit mapping target IDs if present.
    2. Otherwise interpret epd_fact.snomed_code according to mapping.dmd_entity_type:
       - VMPP -> snomed_code is VPPID
       - AMPP -> snomed_code is APPID
       - VMP  -> snomed_code is VPID
       - AMP  -> snomed_code is APID

    Current quantity basis:
    - uses epd_fact.quantity if present
    - otherwise epd_fact.total_quantity
    """
    prescribed_qty = epd_fact.quantity if epd_fact.quantity is not None else epd_fact.total_quantity

    if prescribed_qty is None:
        return EpdReimbursementResult(
            epd_id=epd_fact.id,
            snapshot_month=epd_fact.snapshot_month,
            bnf_presentation_code=epd_fact.bnf_presentation_code,
            snomed_code=epd_fact.snomed_code,
            quantity=prescribed_qty,
            mapping_found=False,
            mapping_entity_type=None,
            mapping_product_level=None,
            selected_result=CandidateSelectionResult(
                strategy=strategy,
                selected=None,
                viable_candidates=[],
                rejected_candidates=[],
                notes=["EPD fact has no quantity or total_quantity."],
            ),
        )

    mapping = (
        BnfSnomedMapping.objects
        .filter(snomed_code=epd_fact.snomed_code)
        .exclude(snomed_code="")
        .order_by("id")
        .first()
    )

    if not mapping:
        return EpdReimbursementResult(
            epd_id=epd_fact.id,
            snapshot_month=epd_fact.snapshot_month,
            bnf_presentation_code=epd_fact.bnf_presentation_code,
            snomed_code=epd_fact.snomed_code,
            quantity=prescribed_qty,
            mapping_found=False,
            mapping_entity_type=None,
            mapping_product_level=None,
            selected_result=CandidateSelectionResult(
                strategy=strategy,
                selected=None,
                viable_candidates=[],
                rejected_candidates=[],
                notes=["No BnfSnomedMapping found for EPD SNOMED code."],
            ),
        )

    notes: list[str] = []
    candidates = []

    entity_type = (mapping.dmd_entity_type or "").strip().upper()
    product_level = (mapping.product_level or "").strip().upper()

    resolved_vmp_id = mapping.vmp_id or (epd_fact.snomed_code if entity_type == "VMP" else "")
    resolved_amp_id = mapping.amp_id or (epd_fact.snomed_code if entity_type == "AMP" else "")
    resolved_vmpp_id = mapping.vmpp_id or (epd_fact.snomed_code if entity_type == "VMPP" else "")
    resolved_ampp_id = mapping.ampp_id or (epd_fact.snomed_code if entity_type == "AMPP" else "")

    # Case 1: direct VMPP mapping
    if resolved_vmpp_id:
        vmpp = Vmpp.objects.filter(vppid=resolved_vmpp_id).first()
        if vmpp and vmpp.vpid:
            built = build_candidate_pack_inputs_for_vpid(
                vpid=vmpp.vpid,
                prescribed_qty=prescribed_qty,
                month=epd_fact.snapshot_month,
            )
            if not built:
                notes.append(f"No candidate packs built for VMPP {resolved_vmpp_id} via VPID {vmpp.vpid}.")
            candidates.extend(built)
        else:
            notes.append(f"Resolved VMPP {resolved_vmpp_id} did not resolve to a VMPP with a usable VPID.")

    # Case 2: direct AMPP mapping
    elif resolved_ampp_id:
        ampp = Ampp.objects.select_related("vmpp").filter(appid=resolved_ampp_id).first()
        if ampp and ampp.vmpp and ampp.vmpp.vpid:
            built = build_candidate_pack_inputs_for_vpid(
                vpid=ampp.vmpp.vpid,
                prescribed_qty=prescribed_qty,
                month=epd_fact.snapshot_month,
            )
            if not built:
                notes.append(f"No candidate packs built for AMPP {resolved_ampp_id} via VPID {ampp.vmpp.vpid}.")
            candidates.extend(built)
        else:
            notes.append(f"Resolved AMPP {resolved_ampp_id} did not resolve to an AMPP/VMPP with a usable VPID.")

    # Case 3: VMP mapping
    elif resolved_vmp_id:
        built = build_candidate_pack_inputs_for_vpid(
            vpid=resolved_vmp_id,
            prescribed_qty=prescribed_qty,
            month=epd_fact.snapshot_month,
        )
        if not built:
            notes.append(f"No candidate packs built for VPID {resolved_vmp_id}.")
        candidates.extend(built)

    # Case 4: AMP mapping
    elif resolved_amp_id:
        ampps = Ampp.objects.select_related("vmpp").filter(amp_id=resolved_amp_id)

        if not ampps.exists():
            notes.append(f"No AMPP rows found for AMP {resolved_amp_id}.")

        seen_vpids = set()

        for ampp in ampps:
            vpid = ampp.vmpp.vpid
            if not vpid:
                notes.append(f"AMPP {ampp.appid} linked to VMPP {ampp.vmpp_id} has no VPID.")
                continue

            if vpid not in seen_vpids:
                seen_vpids.add(vpid)
                built = build_candidate_pack_inputs_for_vpid(
                    vpid=vpid,
                    prescribed_qty=prescribed_qty,
                    month=epd_fact.snapshot_month,
                )
                if not built:
                    notes.append(f"No candidate packs built for VPID {vpid} derived from AMP {resolved_amp_id}.")
                candidates.extend(built)

    else:
        notes.append(
            f"Mapping found for SNOMED {epd_fact.snomed_code}, "
            f"but no resolvable target could be derived from dmd_entity_type={entity_type!r}, "
            f"product_level={product_level!r}."
        )

    evaluations = evaluate_candidate_packs(candidates)
    selected = select_best_candidate(evaluations, strategy=strategy)

    combined_notes = list(selected.notes) + notes

    selected_result = CandidateSelectionResult(
        strategy=selected.strategy,
        selected=selected.selected,
        viable_candidates=selected.viable_candidates,
        rejected_candidates=selected.rejected_candidates,
        notes=combined_notes,
    )

    return EpdReimbursementResult(
        epd_id=epd_fact.id,
        snapshot_month=epd_fact.snapshot_month,
        bnf_presentation_code=epd_fact.bnf_presentation_code,
        snomed_code=epd_fact.snomed_code,
        quantity=prescribed_qty,
        mapping_found=True,
        mapping_entity_type=entity_type or None,
        mapping_product_level=product_level or None,
        selected_result=selected_result,
    )