from __future__ import annotations

from decimal import Decimal

from django.db.models import DecimalField, Sum, Value
from django.db.models.functions import Coalesce

from nhs_odp.models import OdpEpdFact, BnfSnomedMapping
from dmd.models import Vmpp, Ampp, DtMonthlyPrice


def fetch_local_top20_profitability(
    postcode: str | None = None,
    month: str | None = None,
    contractor=None,
) -> list[dict]:
    if not contractor or not contractor.icb or not month:
        return []

    # Replace this with contractor.icb.code once your ICB code is properly populated
    icb_code = "QRL"
    if not icb_code:
        return []

    zero = Value(Decimal("0.00"), output_field=DecimalField(max_digits=18, decimal_places=2))

    base_rows = list(
        OdpEpdFact.objects
        .filter(
            snapshot_month=month,
            icb_code=icb_code,
        )
        .values(
            "bnf_presentation_code",
            "bnf_presentation_name",
            "snomed_code",
        )
        .annotate(
            local_items=Coalesce(Sum("items"), zero),
            local_quantity=Coalesce(Sum("total_quantity"), Sum("quantity"), zero),
            local_nic=Coalesce(Sum("nic"), zero),
            local_actual_cost=Coalesce(Sum("actual_cost"), zero),
        )
        .order_by("-local_quantity", "-local_items", "bnf_presentation_name")[:20]
    )

    enriched_rows: list[dict] = []

    for row in base_rows:
        snomed_code = row["snomed_code"]

        all_mappings_qs = BnfSnomedMapping.objects.filter(snomed_code=snomed_code)

        # Prefer pricing-capable pack mappings first
        pricing_mapping = (
            all_mappings_qs.filter(product_level="PACK", dmd_entity_type="VMPP").first()
            or all_mappings_qs.filter(product_level="PACK", dmd_entity_type="AMPP").first()
        )

        # Fallback mapping just for diagnostics/transparency
        fallback_mapping = all_mappings_qs.first()

        mapping = pricing_mapping or fallback_mapping

        resolved_vmpp_id = None
        resolved_ampp_id = None
        mapping_product_level = None
        mapping_dmd_entity_type = None
        pricing_resolution_status = "no_mapping_found"

        if mapping:
            mapping_product_level = mapping.product_level
            mapping_dmd_entity_type = mapping.dmd_entity_type

            if pricing_mapping:
                if pricing_mapping.dmd_entity_type == "VMPP":
                    vmpp = (
                        Vmpp.objects
                        .filter(vppid=pricing_mapping.snomed_code)
                        .only("vppid")
                        .first()
                    )
                    if vmpp:
                        resolved_vmpp_id = vmpp.vppid
                        pricing_resolution_status = "pack_vmpp_resolved"
                    else:
                        pricing_resolution_status = "pack_vmpp_mapping_but_vmpp_missing"

                elif pricing_mapping.dmd_entity_type == "AMPP":
                    ampp = (
                        Ampp.objects
                        .filter(appid=pricing_mapping.snomed_code)
                        .only("appid", "vmpp_id")
                        .first()
                    )
                    if ampp:
                        resolved_ampp_id = ampp.appid
                        resolved_vmpp_id = ampp.vmpp_id
                        pricing_resolution_status = "pack_ampp_resolved"
                    else:
                        pricing_resolution_status = "pack_ampp_mapping_but_ampp_missing"

            else:
                # Fallback resolution for presentation-level VMP
                if mapping.product_level == "PRESENTATION" and mapping.dmd_entity_type == "VMP":
                    vmpp = (
                        Vmpp.objects
                        .filter(vpid=mapping.snomed_code)
                        .only("vppid")
                        .first()
                    )
                    if vmpp:
                        resolved_vmpp_id = vmpp.vppid
                        pricing_resolution_status = "resolved_from_vmp_to_vmpp"
                    else:
                        pricing_resolution_status = "vmp_no_vmpp_found"

                elif mapping.product_level == "PRESENTATION" and mapping.dmd_entity_type == "AMP":
                    pricing_resolution_status = "mapping_only_presentation_amp"

                else:
                    pricing_resolution_status = (
                        f"mapping_only_{mapping.product_level.lower()}_{mapping.dmd_entity_type.lower()}"
                    )

        dt_price_pence = None
        concession_price_pence = None
        effective_reimbursement_pence = None
        tariff_category_code = None
        tariff_category_label = None

        if resolved_vmpp_id:
            monthly_price = (
                DtMonthlyPrice.objects
                .filter(vmpp_id=resolved_vmpp_id, month=month)
                .only(
                    "dt_price_pence",
                    "concession_price_pence",
                    "tariff_category_code",
                    "tariff_category_label",
                )
                .first()
            )

            if monthly_price:
                dt_price_pence = monthly_price.dt_price_pence
                concession_price_pence = monthly_price.concession_price_pence
                tariff_category_code = monthly_price.tariff_category_code
                tariff_category_label = monthly_price.tariff_category_label

                effective_reimbursement_pence = (
                    concession_price_pence
                    if concession_price_pence is not None
                    else dt_price_pence
                )
            else:
                pricing_resolution_status = f"{pricing_resolution_status}_but_no_monthly_price"

        enriched_rows.append(
            {
                **row,
                "mapping_product_level": mapping_product_level,
                "mapping_dmd_entity_type": mapping_dmd_entity_type,
                "pricing_resolution_status": pricing_resolution_status,
                "resolved_vmpp_id": resolved_vmpp_id,
                "resolved_ampp_id": resolved_ampp_id,
                "dt_price_pence": dt_price_pence,
                "concession_price_pence": concession_price_pence,
                "effective_reimbursement_pence": effective_reimbursement_pence,
                "tariff_category_code": tariff_category_code,
                "tariff_category_label": tariff_category_label,
            }
        )

    return enriched_rows

