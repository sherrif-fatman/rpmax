from datetime import datetime
from decimal import Decimal

from django.db.models import Sum, Value, DecimalField
from django.db.models.functions import Coalesce
from django.http import JsonResponse
from django.views import View
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from dmd.serializers import ProductTrendResponseSerializer
from nhs_odp.models import OdpEpdFact
from nhs_odp.services.epd_queries import (
    ORDERING_MAP,
    get_top_products,
    get_geography_breakdown,
    search_products,
    get_epd_summary,
)


class TopProductsApiView(View):
    """
    API endpoint:
    /api/epd/top-products
    """

    def get(self, request, *args, **kwargs):
        # ---------------------------------------------------------------
        # READ QUERY PARAMS
        # ---------------------------------------------------------------
        month = (request.GET.get("month") or "").strip()
        postcode = (request.GET.get("postcode") or "").strip()
        icb_code = (request.GET.get("icb_code") or "").strip()
        bnf_code_prefix = (request.GET.get("bnf_code_prefix") or "").strip()
        bnf_presentation_code = (request.GET.get("bnf_presentation_code") or "").strip()
        name_contains = (request.GET.get("name_contains") or "").strip()
        ordering = (request.GET.get("ordering") or "-actual_cost").strip()
        limit_raw = (request.GET.get("limit") or "20").strip()

        # ---------------------------------------------------------------
        # VALIDATE MONTH
        # ---------------------------------------------------------------
        if not month:
            return JsonResponse(
                {"error": "Query parameter 'month' is required in YYYY-MM format."},
                status=400,
            )

        try:
            snapshot_month = datetime.strptime(month, "%Y-%m").date().replace(day=1)
        except ValueError:
            return JsonResponse(
                {"error": "Invalid month format. Use YYYY-MM."},
                status=400,
            )

        # ---------------------------------------------------------------
        # VALIDATE LIMIT
        # ---------------------------------------------------------------
        try:
            limit = int(limit_raw)
        except ValueError:
            return JsonResponse(
                {"error": "Query parameter 'limit' must be an integer."},
                status=400,
            )

        if limit < 1 or limit > 100:
            return JsonResponse(
                {"error": "Query parameter 'limit' must be between 1 and 100."},
                status=400,
            )

        # ---------------------------------------------------------------
        # VALIDATE FILTERS
        # ---------------------------------------------------------------
        if not postcode and not icb_code:
            return JsonResponse(
                {"error": "Provide at least one of 'postcode' or 'icb_code'."},
                status=400,
            )

        # ---------------------------------------------------------------
        # VALIDATE ORDERING
        # ---------------------------------------------------------------
        if ordering not in ORDERING_MAP:
            return JsonResponse(
                {
                    "error": (
                        "Invalid ordering. Allowed values: "
                        "-actual_cost, -nic, -items, -quantity, -total_quantity"
                    )
                },
                status=400,
            )

        rows = get_top_products(
            snapshot_month=snapshot_month,
            postcode=postcode or None,
            icb_code=icb_code or None,
            bnf_code_prefix=bnf_code_prefix or None,
            bnf_presentation_code=bnf_presentation_code or None,
            name_contains=name_contains or None,
            limit=limit,
            ordering=ordering,
        )

        def dec_to_str(value):
            return str(value if value is not None else Decimal("0.00"))

        results = [
            {
                "bnf_presentation_code": row["bnf_presentation_code"],
                "bnf_code_prefix": (row["bnf_presentation_code"] or "")[:7],
                "bnf_presentation_name": row["bnf_presentation_name"],
                "snomed_code": row["snomed_code"],
                "items": dec_to_str(row["total_items"]),
                "quantity": dec_to_str(row["total_quantity_value"]),
                "total_quantity": dec_to_str(row["total_total_quantity"]),
                "nic": dec_to_str(row["total_nic"]),
                "actual_cost": dec_to_str(row["total_actual_cost"]),
                "source_row_count": row["total_source_row_count"] or 0,
            }
            for row in rows
        ]

        return JsonResponse(
            {
                "month": month,
                "postcode": postcode or None,
                "icb_code": icb_code or None,
                "bnf_code_prefix": bnf_code_prefix or None,
                "bnf_presentation_code": bnf_presentation_code or None,
                "name_contains": name_contains or None,
                "limit": limit,
                "ordering": ordering,
                "count": len(results),
                "results": results,
            }
        )


class ProductTrendApiView(APIView):
    """
    API endpoint:
    /api/epd/product-trend

    Examples:
    /api/epd/product-trend?postcode=B43&bnf_code_prefix=0212000
    /api/epd/product-trend?postcode=B43&bnf_presentation_code=0212000A0AAABAB
    /api/epd/product-trend?postcode=B43&snomed_code=123456789
    /api/epd/product-trend?icb_code=QOX&bnf_code_prefix=0212000

    Response:
    {
        "local": [...],
        "national": [...]
    }
    """

    def get(self, request, *args, **kwargs):
        postcode = (request.query_params.get("postcode") or "").strip()
        icb_code = (request.query_params.get("icb_code") or "").strip()
        snomed_code = (request.query_params.get("snomed_code") or "").strip()
        bnf_presentation_code = (request.query_params.get("bnf_presentation_code") or "").strip()
        bnf_code_prefix = (request.query_params.get("bnf_code_prefix") or "").strip()

        if not postcode and not icb_code:
            return Response(
                {"detail": "Provide at least one of 'postcode' or 'icb_code'."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        product_filter_count = sum(
            bool(value)
            for value in [snomed_code, bnf_presentation_code, bnf_code_prefix]
        )

        if product_filter_count != 1:
            return Response(
                {
                    "detail": (
                        "Provide exactly one of 'snomed_code', "
                        "'bnf_presentation_code', or 'bnf_code_prefix'."
                    )
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        base_qs = OdpEpdFact.objects.all()

        base_qs = self.apply_product_filter(
            qs=base_qs,
            snomed_code=snomed_code or None,
            bnf_presentation_code=bnf_presentation_code or None,
            bnf_code_prefix=bnf_code_prefix or None,
        )

        local_qs = self.apply_geography_filter(
            qs=base_qs,
            postcode=postcode or None,
            icb_code=icb_code or None,
        )

        payload = {
            "local": self.aggregate_monthly(local_qs),
            "national": self.aggregate_monthly(base_qs),
        }

        serializer = ProductTrendResponseSerializer(payload)
        return Response(serializer.data)

    def apply_product_filter(
        self,
        qs,
        snomed_code=None,
        bnf_presentation_code=None,
        bnf_code_prefix=None,
    ):
        if snomed_code:
            return qs.filter(snomed_code=snomed_code)

        if bnf_presentation_code:
            return qs.filter(bnf_presentation_code=bnf_presentation_code)

        if bnf_code_prefix:
            return qs.filter(bnf_presentation_code__startswith=bnf_code_prefix)

        return qs

    def apply_geography_filter(self, qs, postcode=None, icb_code=None):
        if postcode:
            return qs.filter(postcode__istartswith=postcode)

        if icb_code:
            return qs.filter(icb_code__iexact=icb_code)

        return qs

    def aggregate_monthly(self, qs):
        decimal_output = DecimalField(max_digits=18, decimal_places=2)

        return list(
            qs.values("snapshot_month")
            .annotate(
                actual_cost=Coalesce(
                    Sum("actual_cost"),
                    Value(Decimal("0.00")),
                    output_field=decimal_output,
                ),
                items=Coalesce(
                    Sum("items"),
                    Value(Decimal("0.00")),
                    output_field=decimal_output,
                ),
                total_quantity=Coalesce(
                    Sum("total_quantity"),
                    Value(Decimal("0.00")),
                    output_field=decimal_output,
                ),
            )
            .order_by("snapshot_month")
        )


class GeographyBreakdownApiView(View):
    """
    API endpoint:
    /api/epd/geography-breakdown

    Supports:
    - snomed_code
    - bnf_presentation_code
    - bnf_code_prefix
    """

    def get(self, request, *args, **kwargs):
        # ---------------------------------------------------------------
        # READ QUERY PARAMS
        # ---------------------------------------------------------------
        month = (request.GET.get("month") or "").strip()
        group_by = (request.GET.get("group_by") or "").strip()
        snomed_code = (request.GET.get("snomed_code") or "").strip()
        bnf_presentation_code = (request.GET.get("bnf_presentation_code") or "").strip()
        bnf_code_prefix = (request.GET.get("bnf_code_prefix") or "").strip()
        limit_raw = (request.GET.get("limit") or "100").strip()

        # ---------------------------------------------------------------
        # VALIDATE MONTH
        # ---------------------------------------------------------------
        if not month:
            return JsonResponse(
                {"error": "Query parameter 'month' is required in YYYY-MM format."},
                status=400,
            )

        try:
            snapshot_month = datetime.strptime(month, "%Y-%m").date().replace(day=1)
        except ValueError:
            return JsonResponse(
                {"error": "Invalid month format. Use YYYY-MM."},
                status=400,
            )

        # ---------------------------------------------------------------
        # VALIDATE PRODUCT IDENTIFIER
        # ---------------------------------------------------------------
        if not snomed_code and not bnf_presentation_code and not bnf_code_prefix:
            return JsonResponse(
                {
                    "error": (
                        "Provide at least one of 'snomed_code', "
                        "'bnf_presentation_code', or 'bnf_code_prefix'."
                    )
                },
                status=400,
            )

        # ---------------------------------------------------------------
        # VALIDATE GROUP_BY
        # ---------------------------------------------------------------
        if group_by not in {"postcode", "icb_code"}:
            return JsonResponse(
                {"error": "Query parameter 'group_by' must be 'postcode' or 'icb_code'."},
                status=400,
            )

        # ---------------------------------------------------------------
        # VALIDATE LIMIT
        # ---------------------------------------------------------------
        try:
            limit = int(limit_raw)
        except ValueError:
            return JsonResponse(
                {"error": "Query parameter 'limit' must be an integer."},
                status=400,
            )

        if limit < 1 or limit > 500:
            return JsonResponse(
                {"error": "Query parameter 'limit' must be between 1 and 500."},
                status=400,
            )

        rows = get_geography_breakdown(
            snapshot_month=snapshot_month,
            group_by=group_by,
            snomed_code=snomed_code or None,
            bnf_presentation_code=bnf_presentation_code or None,
            bnf_code_prefix=bnf_code_prefix or None,
            limit=limit,
        )

        def dec_to_str(value):
            return str(value if value is not None else Decimal("0.00"))

        results = []
        for row in rows:
            result_row = {
                "items": dec_to_str(row["total_items"]),
                "quantity": dec_to_str(row["total_quantity_value"]),
                "total_quantity": dec_to_str(row["total_total_quantity"]),
                "nic": dec_to_str(row["total_nic"]),
                "actual_cost": dec_to_str(row["total_actual_cost"]),
                "source_row_count": row["total_source_row_count"] or 0,
                "distinct_presentations": row["distinct_presentations"],
                "distinct_snomed_codes": row["distinct_snomed_codes"],
            }

            # -----------------------------------------------------------
            # Include the chosen geography field
            # -----------------------------------------------------------
            if group_by == "postcode":
                result_row["postcode"] = row["postcode"]
            else:
                result_row["icb_code"] = row["icb_code"]

            # -----------------------------------------------------------
            # In exact mode, include exact product identifiers.
            # In prefix-only mode, expose the searched prefix instead.
            # -----------------------------------------------------------
            if "bnf_presentation_code" in row:
                result_row["bnf_presentation_code"] = row["bnf_presentation_code"]
                result_row["bnf_code_prefix"] = (row["bnf_presentation_code"] or "")[:7]
                result_row["bnf_presentation_name"] = row["bnf_presentation_name"]
                result_row["snomed_code"] = row["snomed_code"]
            else:
                result_row["bnf_code_prefix"] = bnf_code_prefix or None

            results.append(result_row)

        return JsonResponse(
            {
                "month": month,
                "group_by": group_by,
                "snomed_code": snomed_code or None,
                "bnf_presentation_code": bnf_presentation_code or None,
                "bnf_code_prefix": bnf_code_prefix or None,

                # -----------------------------------------------------------
                # match_type = which input field was used
                # match_scope = whether we matched one exact product or a
                # broader BNF prefix family
                # -----------------------------------------------------------
                "match_type": (
                    "snomed_code"
                    if snomed_code
                    else "bnf_presentation_code"
                    if bnf_presentation_code
                    else "bnf_code_prefix"
                ),
                "match_scope": (
                    "exact_product"
                    if snomed_code or bnf_presentation_code
                    else "bnf_family"
                ),
                "limit": limit,
                "count": len(results),
                "results": results,
            }
        )


class ProductSearchApiView(View):
    """
    API endpoint:
    /api/epd/product-search

    Purpose:
    - powers predictive input / autocomplete
    - allows name search and BNF prefix search

    Examples:
    /api/epd/product-search?q=mounjaro
    /api/epd/product-search?q=0601023
    """

    def get(self, request, *args, **kwargs):
        # ---------------------------------------------------------------
        # READ QUERY PARAMS
        # ---------------------------------------------------------------
        query = (request.GET.get("q") or "").strip()
        limit_raw = (request.GET.get("limit") or "20").strip()
        bnf_code_prefix = (request.GET.get("bnf_code_prefix") or "").strip()

        # ---------------------------------------------------------------
        # VALIDATE QUERY
        # ---------------------------------------------------------------
        if not query:
            return JsonResponse(
                {"error": "Query parameter 'q' is required."},
                status=400,
            )

        # ---------------------------------------------------------------
        # VALIDATE LIMIT
        # ---------------------------------------------------------------
        try:
            limit = int(limit_raw)
        except ValueError:
            return JsonResponse(
                {"error": "Query parameter 'limit' must be an integer."},
                status=400,
            )

        if limit < 1 or limit > 50:
            return JsonResponse(
                {"error": "Query parameter 'limit' must be between 1 and 50."},
                status=400,
            )

        rows = search_products(
            query=query,
            bnf_code_prefix=bnf_code_prefix or None,
            limit=limit,
        )

        results = [
            {
                "bnf_presentation_code": row["bnf_presentation_code"],
                "bnf_code_prefix": (row["bnf_presentation_code"] or "")[:7],
                "bnf_presentation_name": row["bnf_presentation_name"],
                "snomed_code": row["snomed_code"],
                "usage_count": row["usage_count"],
            }
            for row in rows
        ]

        return JsonResponse(
            {
                "query": query,
                "bnf_code_prefix": bnf_code_prefix or None,
                "limit": limit,
                "count": len(results),
                "results": results,
            }
        )


class EpdSummaryApiView(View):
    """
    API endpoint:
    /api/epd/summary

    Examples:
    /api/epd/summary?month=2026-01&postcode=B43
    /api/epd/summary?month=2026-01&icb_code=QUA
    /api/epd/summary?month=2026-01&bnf_code_prefix=0601023&postcode=B43
    /api/epd/summary?month=2026-01&snomed_code=42602711000001105&postcode=B43
    """

    def get(self, request, *args, **kwargs):
        # ---------------------------------------------------------------
        # READ QUERY PARAMS
        # ---------------------------------------------------------------
        month = (request.GET.get("month") or "").strip()
        postcode = (request.GET.get("postcode") or "").strip()
        icb_code = (request.GET.get("icb_code") or "").strip()
        snomed_code = (request.GET.get("snomed_code") or "").strip()
        bnf_presentation_code = (request.GET.get("bnf_presentation_code") or "").strip()
        bnf_code_prefix = (request.GET.get("bnf_code_prefix") or "").strip()

        # ---------------------------------------------------------------
        # VALIDATE MONTH
        # ---------------------------------------------------------------
        if not month:
            return JsonResponse(
                {"error": "Query parameter 'month' is required in YYYY-MM format."},
                status=400,
            )

        try:
            snapshot_month = datetime.strptime(month, "%Y-%m").date().replace(day=1)
        except ValueError:
            return JsonResponse(
                {"error": "Invalid month format. Use YYYY-MM."},
                status=400,
            )

        # ---------------------------------------------------------------
        # VALIDATE FILTERS
        # ---------------------------------------------------------------
        # Require at least one non-month filter so users do not
        # accidentally request a whole-month national summary unless we
        # explicitly decide to support that later.
        # ---------------------------------------------------------------
        if not any(
            [
                postcode,
                icb_code,
                snomed_code,
                bnf_presentation_code,
                bnf_code_prefix,
            ]
        ):
            return JsonResponse(
                {
                    "error": (
                        "Provide at least one filter in addition to 'month': "
                        "'postcode', 'icb_code', 'snomed_code', "
                        "'bnf_presentation_code', or 'bnf_code_prefix'."
                    )
                },
                status=400,
            )

        summary = get_epd_summary(
            snapshot_month=snapshot_month,
            postcode=postcode or None,
            icb_code=icb_code or None,
            snomed_code=snomed_code or None,
            bnf_presentation_code=bnf_presentation_code or None,
            bnf_code_prefix=bnf_code_prefix or None,
        )

        def dec_to_str(value):
            return str(value if value is not None else Decimal("0.00"))

        return JsonResponse(
            {
                "month": month,
                "postcode": postcode or None,
                "icb_code": icb_code or None,
                "snomed_code": snomed_code or None,
                "bnf_presentation_code": bnf_presentation_code or None,
                "bnf_code_prefix": bnf_code_prefix or None,
                "match_type": (
                    "snomed_code"
                    if snomed_code
                    else "bnf_presentation_code"
                    if bnf_presentation_code
                    else "bnf_code_prefix"
                    if bnf_code_prefix
                    else "geography_only"
                ),
                "match_scope": (
                    "exact_product"
                    if snomed_code or bnf_presentation_code
                    else "bnf_family"
                    if bnf_code_prefix
                    else "geographic_slice"
                ),
                "summary": {
                    "matched_fact_rows": summary["matched_fact_rows"] or 0,
                    "total_items": dec_to_str(summary["total_items"]),
                    "total_quantity": dec_to_str(summary["total_quantity_value"]),
                    "total_total_quantity": dec_to_str(summary["total_total_quantity"]),
                    "total_nic": dec_to_str(summary["total_nic"]),
                    "total_actual_cost": dec_to_str(summary["total_actual_cost"]),
                    "total_source_row_count": summary["total_source_row_count"] or 0,
                    "distinct_presentations": summary["distinct_presentations"] or 0,
                    "distinct_snomed_codes": summary["distinct_snomed_codes"] or 0,
                    "distinct_bnf_prefixes": summary["distinct_bnf_prefixes"] or 0,
                    "distinct_postcodes": summary["distinct_postcodes"] or 0,
                    "distinct_icb_codes": summary["distinct_icb_codes"] or 0,
                },
            }
        )