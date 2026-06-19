# beginning of logic for calculating profitability and applying pricing rules for calculation

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, ROUND_CEILING

from typing import Optional


@dataclass(frozen=True)
class ReimbursementEstimate:
    prescribed_qty: Decimal
    pack_size: Decimal
    pack_price_pence: Decimal
    spec_contcd: Optional[str]

    pricing_basis: str
    calculation_mode: str

    unit_price_pence: Decimal
    quantity_billed: Decimal
    packs_billed: Decimal
    reimbursement_pence: Decimal

    assumption_level: str
    notes: list[str]


def _to_decimal(value) -> Decimal:
    if isinstance(value, Decimal):
        return value
    return Decimal(str(value))


def _ceil_div(numerator: Decimal, denominator: Decimal) -> Decimal:
    return (numerator / denominator).quantize(Decimal("1"), rounding=ROUND_CEILING)


def estimate_reimbursement_for_candidate(
    prescribed_qty,
    pack_size,
    pack_price_pence,
    spec_contcd: Optional[str] = None,
    pricing_basis: str = "dt",
) -> ReimbursementEstimate:
    """
    Estimate reimbursement for a single candidate pack.

    Rules:
    - No special container: reimburse proportionally at unit price.
    - 0001: whole outer pack cannot be split -> round up to whole packs.
    - 0002: sub-pack special container. For now, conservative fallback:
            round up to whole outer packs until sub-pack structure is available.

    All money values are in pence.
    """

    qty = _to_decimal(prescribed_qty)
    size = _to_decimal(pack_size)
    pack_price = _to_decimal(pack_price_pence)
    spec = spec_contcd or None

    notes: list[str] = []

    if qty <= 0:
        raise ValueError("prescribed_qty must be greater than 0")

    if size <= 0:
        raise ValueError("pack_size must be greater than 0")

    if pack_price < 0:
        raise ValueError("pack_price_pence cannot be negative")

    unit_price = pack_price / size

    if spec == "0001":
        packs_billed = _ceil_div(qty, size)
        quantity_billed = packs_billed * size
        reimbursement = packs_billed * pack_price

        mode = "whole_pack"
        assumption_level = "exact"
        notes.append("SPEC_CONTCD 0001: whole pack cannot be split.")

    elif spec == "0002":
        packs_billed = _ceil_div(qty, size)
        quantity_billed = packs_billed * size
        reimbursement = packs_billed * pack_price

        mode = "subpack_fallback_whole_pack"
        assumption_level = "inferred"
        notes.append("SPEC_CONTCD 0002: sub-pack special container.")
        notes.append("Using conservative whole-pack fallback until sub-pack structure is modelled.")

    else:
        packs_billed = qty / size
        quantity_billed = qty
        reimbursement = unit_price * qty

        mode = "unit"
        assumption_level = "exact"
        notes.append("No special container rule applied.")

    return ReimbursementEstimate(
        prescribed_qty=qty,
        pack_size=size,
        pack_price_pence=pack_price,
        spec_contcd=spec,
        pricing_basis=pricing_basis,
        calculation_mode=mode,
        unit_price_pence=unit_price,
        quantity_billed=quantity_billed,
        packs_billed=packs_billed,
        reimbursement_pence=reimbursement,
        assumption_level=assumption_level,
        notes=notes,
    )



@dataclass(frozen=True)
class CandidatePackInput:
    vppid: str
    appid: Optional[str]
    prescribed_qty: Decimal
    pack_size: Optional[Decimal]
    pack_price_pence: Optional[Decimal]
    spec_contcd: Optional[str] = None
    pricing_basis: str = "dt"


@dataclass(frozen=True)
class CandidatePackEvaluation:
    vppid: str
    appid: Optional[str]
    prescribed_qty: Decimal
    pack_size: Optional[Decimal]
    pack_price_pence: Optional[Decimal]
    spec_contcd: Optional[str]
    pricing_basis: str

    is_viable: bool
    rejection_reason: Optional[str]

    reimbursement: Optional[ReimbursementEstimate]

#evaluation of candidate pack
def evaluate_candidate_pack(candidate: CandidatePackInput) -> CandidatePackEvaluation:
    """
    Evaluate a single candidate pack.

    A candidate is viable only if it has:
    - vppid
    - prescribed_qty
    - pack_size
    - pack_price_pence

    If viable, run the reimbursement calculator and return the estimate.
    If not viable, return a structured rejection result instead of raising.
    """

    if not candidate.vppid:
        return CandidatePackEvaluation(
            vppid=candidate.vppid,
            appid=candidate.appid,
            prescribed_qty=candidate.prescribed_qty,
            pack_size=candidate.pack_size,
            pack_price_pence=candidate.pack_price_pence,
            spec_contcd=candidate.spec_contcd,
            pricing_basis=candidate.pricing_basis,
            is_viable=False,
            rejection_reason="missing_vppid",
            reimbursement=None,
        )

    if candidate.pack_size is None:
        return CandidatePackEvaluation(
            vppid=candidate.vppid,
            appid=candidate.appid,
            prescribed_qty=candidate.prescribed_qty,
            pack_size=candidate.pack_size,
            pack_price_pence=candidate.pack_price_pence,
            spec_contcd=candidate.spec_contcd,
            pricing_basis=candidate.pricing_basis,
            is_viable=False,
            rejection_reason="missing_pack_size",
            reimbursement=None,
        )

    if candidate.pack_price_pence is None:
        return CandidatePackEvaluation(
            vppid=candidate.vppid,
            appid=candidate.appid,
            prescribed_qty=candidate.prescribed_qty,
            pack_size=candidate.pack_size,
            pack_price_pence=candidate.pack_price_pence,
            spec_contcd=candidate.spec_contcd,
            pricing_basis=candidate.pricing_basis,
            is_viable=False,
            rejection_reason="missing_pack_price",
            reimbursement=None,
        )

    estimate = estimate_reimbursement_for_candidate(
        prescribed_qty=candidate.prescribed_qty,
        pack_size=candidate.pack_size,
        pack_price_pence=candidate.pack_price_pence,
        spec_contcd=candidate.spec_contcd,
        pricing_basis=candidate.pricing_basis,
    )

    return CandidatePackEvaluation(
        vppid=candidate.vppid,
        appid=candidate.appid,
        prescribed_qty=candidate.prescribed_qty,
        pack_size=candidate.pack_size,
        pack_price_pence=candidate.pack_price_pence,
        spec_contcd=candidate.spec_contcd,
        pricing_basis=candidate.pricing_basis,
        is_viable=True,
        rejection_reason=None,
        reimbursement=estimate,
    )

# logic for seleting the best pack size for use in the profitability calculation

@dataclass(frozen=True)
class CandidateSelectionResult:
    strategy: str
    selected: Optional[CandidatePackEvaluation]
    viable_candidates: list[CandidatePackEvaluation]
    rejected_candidates: list[CandidatePackEvaluation]
    notes: list[str]


def evaluate_candidate_packs(
    candidates: list[CandidatePackInput],
) -> list[CandidatePackEvaluation]:
    """
    Evaluate a list of candidate packs and return all evaluations.
    """
    return [evaluate_candidate_pack(candidate) for candidate in candidates]

def select_best_candidate(
    evaluations: list[CandidatePackEvaluation],
    strategy: str = "most_likely",
) -> CandidateSelectionResult:
    """
    Select the best candidate from a list of evaluated candidate packs.

    Supported strategies:
    - lowest_reimbursement
    - highest_reimbursement
    - most_likely

    'most_likely' is a first-pass heuristic:
    1. prefer viable candidates
    2. prefer exact over inferred
    3. prefer candidates with an APPID
    4. prefer the smallest reimbursement overage above prescribed qty
    5. then prefer lower reimbursement
    """

    viable = [e for e in evaluations if e.is_viable and e.reimbursement is not None]
    rejected = [e for e in evaluations if not e.is_viable]

    notes: list[str] = []

    if not viable:
        notes.append("No viable candidates available.")
        return CandidateSelectionResult(
            strategy=strategy,
            selected=None,
            viable_candidates=viable,
            rejected_candidates=rejected,
            notes=notes,
        )

    if strategy == "lowest_reimbursement":
        selected = min(
            viable,
            key=lambda e: e.reimbursement.reimbursement_pence,
        )
        notes.append("Selected candidate with lowest reimbursement.")

    elif strategy == "highest_reimbursement":
        selected = max(
            viable,
            key=lambda e: e.reimbursement.reimbursement_pence,
        )
        notes.append("Selected candidate with highest reimbursement.")

    elif strategy == "most_likely":
        def most_likely_key(e: CandidatePackEvaluation):
            r = e.reimbursement
            assert r is not None

            overage = r.quantity_billed - r.prescribed_qty
            exact_rank = 0 if r.assumption_level == "exact" else 1
            appid_rank = 0 if e.appid else 1

            return (
                exact_rank,
                appid_rank,
                overage,
                r.reimbursement_pence,
            )

        selected = min(viable, key=most_likely_key)
        notes.append("Selected candidate using first-pass most-likely heuristic.")
        notes.append("Heuristic prefers exact calculations, linked AMPPs, lower overage, then lower reimbursement.")

    else:
        raise ValueError(f"Unsupported strategy: {strategy}")

    return CandidateSelectionResult(
        strategy=strategy,
        selected=selected,
        viable_candidates=viable,
        rejected_candidates=rejected,
        notes=notes,
    )