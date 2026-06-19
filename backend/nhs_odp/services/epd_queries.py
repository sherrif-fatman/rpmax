from django.db.models import Sum, Count, Q
from nhs_odp.models import OdpEpdFact



# -------------------------------------------------------------------
# ORDERING MAP
# -------------------------------------------------------------------
# Maps API-friendly ordering params to actual annotated field names.
# -------------------------------------------------------------------
ORDERING_MAP = {
    "-actual_cost": "-total_actual_cost",
    "-nic": "-total_nic",
    "-items": "-total_items",
    "-quantity": "-total_quantity_value",
    "-total_quantity": "-total_total_quantity",
}


# -------------------------------------------------------------------
# TOP PRODUCTS
# -------------------------------------------------------------------
def get_top_products(
    *,
    snapshot_month,
    postcode=None,
    icb_code=None,
    bnf_code_prefix=None,
    bnf_presentation_code=None,
    name_contains=None,
    limit=20,
    ordering="-actual_cost",
):
    """
    Return top products for a given month and geography.

    Optional:
    - bnf_code_prefix: pharmacist-friendly 7-digit BNF family filter
    - bnf_presentation_code: exact presentation filter
    - name_contains: partial product-name filter
    """

    qs = OdpEpdFact.objects.filter(snapshot_month=snapshot_month)

    # ---------------------------------------------------------------
    # GEOGRAPHY FILTERS
    # ---------------------------------------------------------------
    if postcode:
        qs = qs.filter(postcode__istartswith=postcode.strip())

    if icb_code:
        qs = qs.filter(icb_code__iexact=icb_code.strip())

    # ---------------------------------------------------------------
    # PRODUCT FILTERS
    # ---------------------------------------------------------------
    if bnf_code_prefix:
        qs = qs.filter(
            bnf_presentation_code__startswith=str(bnf_code_prefix).strip()
        )

    if bnf_presentation_code:
        qs = qs.filter(
            bnf_presentation_code=str(bnf_presentation_code).strip()
        )

    if name_contains:
        qs = qs.filter(
            bnf_presentation_name__icontains=name_contains.strip()
        )

    order_by_field = ORDERING_MAP[ordering]

    return (
        qs.values(
            "bnf_presentation_code",
            "bnf_presentation_name",
            "snomed_code",
        )
        .annotate(
            total_items=Sum("items"),
            total_quantity_value=Sum("quantity"),
            total_total_quantity=Sum("total_quantity"),
            total_nic=Sum("nic"),
            total_actual_cost=Sum("actual_cost"),
            total_source_row_count=Sum("source_row_count"),
        )
        .order_by(order_by_field, "bnf_presentation_name")[:limit]
    )


# -------------------------------------------------------------------
# PRODUCT TREND
# -------------------------------------------------------------------
def get_product_trend(
    *,
    postcode=None,
    icb_code=None,
    snomed_code=None,
    bnf_presentation_code=None,
    bnf_code_prefix=None,
):
    """
    Return month-by-month trend data for a product within a geography.

    Product matching options:
    - snomed_code: exact match
    - bnf_presentation_code: exact match
    - bnf_code_prefix: prefix match on the BNF presentation code

    Notes:
    - bnf_code_prefix is intended to support pharmacist-friendly searching
      using the familiar first 7 digits of the BNF code.
    - Prefix matching may return multiple related presentations.
    """

    qs = OdpEpdFact.objects.all()

    # ---------------------------------------------------------------
    # GEOGRAPHY FILTERS
    # ---------------------------------------------------------------
    if postcode:
        qs = qs.filter(postcode__istartswith=postcode.strip())

    if icb_code:
        qs = qs.filter(icb_code__iexact=icb_code.strip())

    # ---------------------------------------------------------------
    # PRODUCT FILTERS
    # ---------------------------------------------------------------
    if snomed_code:
        qs = qs.filter(snomed_code=str(snomed_code).strip())

    if bnf_presentation_code:
        qs = qs.filter(bnf_presentation_code=str(bnf_presentation_code).strip())

    if bnf_code_prefix:
        qs = qs.filter(bnf_presentation_code__startswith=str(bnf_code_prefix).strip())

    # ---------------------------------------------------------------
    # GROUP BY MONTH
    # ---------------------------------------------------------------
    # If a BNF prefix is used, multiple related presentations may be
    # combined in the same month. In that case we group only by month.
    #
    # If an exact identifier is used, we keep product fields in the output
    # because there should only be one exact presentation/product line.
    # ---------------------------------------------------------------
    if bnf_code_prefix and not snomed_code and not bnf_presentation_code:
        return (
            qs.values("snapshot_month")
            .annotate(
                total_items=Sum("items"),
                total_quantity_value=Sum("quantity"),
                total_total_quantity=Sum("total_quantity"),
                total_nic=Sum("nic"),
                total_actual_cost=Sum("actual_cost"),
                total_source_row_count=Sum("source_row_count"),
                distinct_presentations=Count("bnf_presentation_code", distinct=True),
                distinct_snomed_codes=Count("snomed_code", distinct=True),
            )
            .order_by("snapshot_month")
        )

    return (
        qs.values(
            "snapshot_month",
            "bnf_presentation_code",
            "bnf_presentation_name",
            "snomed_code",
        )
        .annotate(
            total_items=Sum("items"),
            total_quantity_value=Sum("quantity"),
            total_total_quantity=Sum("total_quantity"),
            total_nic=Sum("nic"),
            total_actual_cost=Sum("actual_cost"),
            total_source_row_count=Sum("source_row_count"),
        )
        .order_by("snapshot_month")
    )


# -------------------------------------------------------------------
# GEOGRAPHY BREAKDOWN
# -------------------------------------------------------------------
def get_geography_breakdown(
    *,
    snapshot_month,
    group_by,
    snomed_code=None,
    bnf_presentation_code=None,
    bnf_code_prefix=None,
    limit=100,
):
    """
    Return a geographic breakdown for a product in a single month.

    Product matching options:
    - snomed_code: exact
    - bnf_presentation_code: exact
    - bnf_code_prefix: first 7 digits / prefix match
    """

    qs = OdpEpdFact.objects.filter(snapshot_month=snapshot_month)

    # ---------------------------------------------------------------
    # PRODUCT FILTERS
    # ---------------------------------------------------------------
    if snomed_code:
        qs = qs.filter(snomed_code=str(snomed_code).strip())

    if bnf_presentation_code:
        qs = qs.filter(bnf_presentation_code=str(bnf_presentation_code).strip())

    if bnf_code_prefix:
        qs = qs.filter(bnf_presentation_code__startswith=str(bnf_code_prefix).strip())

    # ---------------------------------------------------------------
    # GROUP FIELD SELECTION
    # ---------------------------------------------------------------
    # If bnf_code_prefix is used without a more exact identifier, multiple
    # presentations may be returned. In that case we should group only by
    # the geography field, not by presentation fields.
    # ---------------------------------------------------------------
    prefix_only_mode = bnf_code_prefix and not snomed_code and not bnf_presentation_code

    if group_by == "postcode":
        base_geo_field = "postcode"
        secondary_order = "postcode"
    elif group_by == "icb_code":
        base_geo_field = "icb_code"
        secondary_order = "icb_code"
    else:
        raise ValueError("group_by must be either 'postcode' or 'icb_code'")

    if prefix_only_mode:
        group_fields = [base_geo_field]
    else:
        group_fields = [
            base_geo_field,
            "bnf_presentation_code",
            "bnf_presentation_name",
            "snomed_code",
        ]

    return (
        qs.values(*group_fields)
        .annotate(
            total_items=Sum("items"),
            total_quantity_value=Sum("quantity"),
            total_total_quantity=Sum("total_quantity"),
            total_nic=Sum("nic"),
            total_actual_cost=Sum("actual_cost"),
            total_source_row_count=Sum("source_row_count"),
            distinct_presentations=Count("bnf_presentation_code", distinct=True),
            distinct_snomed_codes=Count("snomed_code", distinct=True),
        )
        .order_by("-total_actual_cost", secondary_order)[:limit]
    )


# -------------------------------------------------------------------
# PRODUCT SEARCH / LOOKUP
# -------------------------------------------------------------------
def search_products(*, query, bnf_code_prefix=None, limit=20):
    """
    Search products for predictive input / autocomplete.

    Supports:
    - BNF prefix search, e.g. "0601023"
    - partial product name search, e.g. "mounjaro"
    - exact/partial SNOMED or presentation code if pasted in

    Returns distinct product candidates for the UI to choose from.
    """

    query = (query or "").strip()
    bnf_code_prefix = (bnf_code_prefix or "").strip()

    qs = OdpEpdFact.objects.all()

    # ---------------------------------------------------------------
    # Scope to BNF family FIRST (this is critical)
    # ---------------------------------------------------------------
    if bnf_code_prefix:
        qs = qs.filter(
            bnf_presentation_code__startswith=bnf_code_prefix
        )

    # ---------------------------------------------------------------
    # SEARCH STRATEGY
    # ---------------------------------------------------------------
    # If the query is numeric, search by the start of the presentation
    # code as well as SNOMED.
    #
    # Otherwise search by presentation name.
    # ---------------------------------------------------------------
    if query:
        if query.isdigit():
            qs = qs.filter(
                Q(bnf_presentation_code__startswith=query) |
                Q(snomed_code__startswith=query)
            )
        else:
            qs = qs.filter(
                bnf_presentation_name__icontains=query
            )

    # ---------------------------------------------------------------
    # DISTINCT PRODUCT CANDIDATES
    # ---------------------------------------------------------------
    return (
        qs.values(
            "bnf_presentation_code",
            "bnf_presentation_name",
            "snomed_code",
        )
        .annotate(
            usage_count=Count("id"),
        )
        .order_by("-usage_count", "bnf_presentation_name")[:limit]
    )

def get_epd_summary(
    *,
    snapshot_month,
    postcode=None,
    icb_code=None,
    snomed_code=None,
    bnf_presentation_code=None,
    bnf_code_prefix=None,
):
    """
    Return headline summary metrics for a filtered EPD slice.

    This endpoint is intended for dashboard cards / overview panels.

    Supported filters:
    - snapshot_month (required)
    - postcode (prefix match)
    - icb_code (exact match)
    - snomed_code (exact match)
    - bnf_presentation_code (exact match)
    - bnf_code_prefix (prefix match on BNF presentation code)

    Notes:
    - postcode uses prefix matching so outward-code searches work.
    - bnf_code_prefix supports pharmacist-friendly 7-digit BNF family searches.
    """

    # ---------------------------------------------------------------
    # BASE QUERYSET
    # ---------------------------------------------------------------
    # Summary always starts from a single month to avoid mixing periods.
    # ---------------------------------------------------------------
    qs = OdpEpdFact.objects.filter(snapshot_month=snapshot_month)

    # ---------------------------------------------------------------
    # GEOGRAPHY FILTERS
    # ---------------------------------------------------------------
    if postcode:
        qs = qs.filter(postcode__istartswith=postcode.strip())

    if icb_code:
        qs = qs.filter(icb_code__iexact=icb_code.strip())

    # ---------------------------------------------------------------
    # PRODUCT FILTERS
    # ---------------------------------------------------------------
    if snomed_code:
        qs = qs.filter(snomed_code=str(snomed_code).strip())

    if bnf_presentation_code:
        qs = qs.filter(bnf_presentation_code=str(bnf_presentation_code).strip())

    if bnf_code_prefix:
        qs = qs.filter(bnf_presentation_code__startswith=str(bnf_code_prefix).strip())

    # ---------------------------------------------------------------
    # AGGREGATE TOTALS
    # ---------------------------------------------------------------
    totals = qs.aggregate(
    total_items=Sum("items"),
    total_quantity_value=Sum("quantity"),
    total_total_quantity=Sum("total_quantity"),
    total_nic=Sum("nic"),
    total_actual_cost=Sum("actual_cost"),
    total_source_row_count=Sum("source_row_count"),
    matched_fact_rows=Count("pk"),
    distinct_presentations=Count("bnf_presentation_code", distinct=True),
    distinct_snomed_codes=Count("snomed_code", distinct=True),
    distinct_postcodes=Count("postcode", distinct=True),
    distinct_icb_codes=Count("icb_code", distinct=True),
    )

    # ---------------------------------------------------------------
    # DISTINCT BNF PREFIX COUNT
    # ---------------------------------------------------------------
    # There is no DB field for the pharmacist-friendly 7-digit prefix,
    # so we derive it in Python from the distinct presentation codes.
    # This is acceptable here because it is summary metadata, not the
    # main high-volume result payload.
    # ---------------------------------------------------------------
    distinct_prefixes = set()

    for code in qs.values_list("bnf_presentation_code", flat=True).distinct():
        if code:
            distinct_prefixes.add(code[:7])

    totals["distinct_bnf_prefixes"] = len(distinct_prefixes)

    return totals