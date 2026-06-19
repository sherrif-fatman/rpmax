from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework import status

from dmd.models import Vmpp
from datetime import date, datetime
from dmd.serializers import DtPriceHistoryResponseSerializer, DtSeriesResponseSerializer, Top5ResponseSerializer, Top30ResponseSerializer
from dmd.services.residual import get_top5_for_vppid, get_top30_global
from dmd.services.concessions import get_concessions_map
#from dmd.services.concessions import get_concession_price_pence --- could be redundant now
from dmd.models.maindb import DtConcession, Vmpp, DtMonthlyPrice
from dmd.serializers import ConcessionsResponseSerializer
from dateutil.relativedelta import relativedelta
from dmd.models import DtPriceHistory
from django.db.models import Max, OuterRef, Subquery, IntegerField, DateField
from django.db.models.functions import Coalesce, Cast
from dmd.utils.dt_month import parse_month_param_or_default, default_dt_month
from dmd.utils.money_conv import pence_to_gbp
from dmd.services.concessions import get_concession_price_pence






class Top5ResidualView(APIView):
    def get(self, request, vppid: str):
        try:
            vmpp = Vmpp.objects.only("vppid", "nm").get(vppid=vppid)
        except Vmpp.DoesNotExist:
            return Response({"error": "VPPID not found"}, status=status.HTTP_404_NOT_FOUND)

        # optional ?month=YYYY-MM, else latest available DT month
        month_param = (request.query_params.get("month") or "").strip()
        try:
            month = parse_month_param_or_default(month_param or None)
        except ValueError:
            return Response({"error": "Invalid month format. Use YYYY-MM"}, status=status.HTTP_400_BAD_REQUEST)

        qs = list(get_top5_for_vppid(vppid=vppid, limit=5, month=month))

        # Listing DT: take it from first row annotations if present
        if qs:
            base_dt = getattr(qs[0], "dt_price", None)
            conc = getattr(qs[0], "concession_price", None)
            effective_dt = getattr(qs[0], "effective_dt_price", None)
            pay_catcd = getattr(qs[0], "pay_catcd", None)
        else:
            # no AMPP rows (rare), fall back to fact table for listing panel
            row = (
                DtMonthlyPrice.objects
                .filter(vmpp_id=vppid, month=month)
                .values("dt_price_pence", "tariff_category_code")
                .first()
                )

            base_dt = row["dt_price_pence"] if row else None
            conc = get_concession_price_pence(vppid, month)
            effective_dt = conc if conc is not None else base_dt
            pay_catcd = row["tariff_category_code"] if row else None

        uplift = (effective_dt - base_dt) if (effective_dt is not None and base_dt is not None) else 0

        payload = {
            "listing": {
                "vppid": vmpp.vppid,
                "name": getattr(vmpp, "nm", None),

                # serializer expects dt; set to the chosen month (DateField recommended)
                "dt": month,

                # if you want, you can pull category code from DtMonthlyPrice too
                "pay_catcd": pay_catcd,

                "dt_price_pence": base_dt,
                "dt_price": pence_to_gbp(base_dt),

                "dt_base_price_pence": base_dt,
                "dt_effective_price_pence": effective_dt,
                "dt_effective_price": pence_to_gbp(effective_dt),
                "is_concession": conc is not None,
                "dt_uplift_pence": uplift,
            },
            "top5": [
                {
                    "appid": row.appid,
                    "gtin": row.gtin,
                    "product_name": row.product_name,
                    "supplier": row.supplier_name,

                    "purchase_price_pence": int(row.purchase_price) if row.purchase_price is not None else None,
                    "purchase_price": pence_to_gbp(int(row.purchase_price)) if row.purchase_price is not None else None,

                    "residual_profit_per_pack_pence": int(row.residual_profit_per_pack) if row.residual_profit_per_pack is not None else None,
                    "residual_profit_per_pack": pence_to_gbp(int(row.residual_profit_per_pack)) if row.residual_profit_per_pack is not None else None,
                }
                for row in qs
            ],
        }

        serializer = Top5ResponseSerializer(data=payload)
        serializer.is_valid(raise_exception=True)
        return Response(serializer.data, status=status.HTTP_200_OK)

class VmppOptionsView(APIView):
    def get(self, request):
        limit = int(request.query_params.get("limit", 50))
        q = (request.query_params.get("q") or "").strip()

        month_param = (request.query_params.get("month") or "").strip()
        try:
            month = parse_month_param_or_default(month_param or None)
        except ValueError:
            return Response(
                {"error": "Invalid month format. Use YYYY-MM"},
                status=status.HTTP_400_BAD_REQUEST
            )

        qs = (
            Vmpp.objects
            .filter(dt_months__month=month)                  # only listings with DT data for this month
            .filter(ampps__price__price__isnull=False)      # only listings with priced packs
            .exclude(nm__isnull=True)
            .exclude(nm__exact="")
        )

        if q:
            qs = qs.filter(nm__icontains=q)

        qs = (
            qs.order_by("nm")
              .values("vppid", "nm")
              .distinct()[:limit]
        )

        data = [{"vppid": r["vppid"], "label": r["nm"]} for r in qs]
        return Response(data, status=status.HTTP_200_OK)

class VmppDtHistoryView(APIView):
    def get(self, request, vppid: str):
        months = int(request.query_params.get("months", 12))
        months = max(1, min(months, 60))

        try:
            Vmpp.objects.only("vppid").get(vppid=vppid)
        except Vmpp.DoesNotExist:
            return Response({"error": "VPPID not found"}, status=status.HTTP_404_NOT_FOUND)

        latest = DtMonthlyPrice.objects.aggregate(m=Max("month"))["m"]
        if latest is None:
            return Response({"error": "No DT monthly data available"}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

        start_month = latest - relativedelta(months=months - 1)

        rows = (
            DtMonthlyPrice.objects
            .filter(vmpp_id=vppid, month__gte=start_month, month__lte=latest)
            .order_by("month")
            .values("month", "dt_price_pence", "concession_price_pence")
        )

        points = []
        for r in rows:
            base_dt = r["dt_price_pence"]
            conc = r["concession_price_pence"]
            effective = conc if conc is not None else base_dt
            points.append({"month": r["month"], "price_pence": effective})

        payload = {"vppid": vppid, "months": months, "points": points}

        serializer = DtPriceHistoryResponseSerializer(data=payload)
        serializer.is_valid(raise_exception=True)
        return Response(serializer.data, status=status.HTTP_200_OK)



class Top30ResidualView(APIView):
    def get(self, request):
        limit = int(request.query_params.get("limit", 30))
        limit = max(1, min(limit, 100))

        month_param = (request.query_params.get("month") or "").strip()
        try:
            month = parse_month_param_or_default(month_param or None)
        except ValueError:
            return Response(
                {"error": "Invalid month format. Use YYYY-MM"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        qs = list(get_top30_global(limit=limit, month=month))

        items = []
        for row in qs:
            base_dt = getattr(row, "dt_price", None)
            conc = getattr(row, "concession_price", None)
            effective_dt = getattr(row, "effective_dt_price", None)

            uplift = (effective_dt - base_dt) if (
                effective_dt is not None and base_dt is not None
            ) else 0

            # -----------------------------------------------------------
            # These are now annotated directly in pence by get_top30_global
            # so we should not convert from the raw decimal GBP field here.
            # -----------------------------------------------------------
            purchase_price_pence = getattr(row, "purchase_price_pence", None)
            residual_pence = getattr(row, "residual_profit_per_pack", None)

            items.append({
                "vppid": row.vmpp_id,
                "listing_name": getattr(row.vmpp, "nm", None),

                "appid": row.appid,
                "gtin": getattr(row, "gtin", None),
                "product_name": getattr(row, "product_name", None),
                "supplier": getattr(row, "supplier_name", None),

                "dt_price_pence": base_dt,
                "dt_price": pence_to_gbp(base_dt),

                "dt_base_price_pence": base_dt,
                "dt_effective_price_pence": effective_dt,
                "dt_effective_price": pence_to_gbp(effective_dt),
                "is_concession": conc is not None,
                "dt_uplift_pence": uplift,

                "purchase_price_pence": purchase_price_pence,
                "purchase_price": pence_to_gbp(purchase_price_pence),

                "residual_profit_per_pack_pence": residual_pence,
                "residual_profit_per_pack": pence_to_gbp(residual_pence),
            })

        payload = {
            "limit": limit,
            "items": items,
        }

        serializer = Top30ResponseSerializer(data=payload)
        serializer.is_valid(raise_exception=True)
        return Response(serializer.data, status=status.HTTP_200_OK)


#concessions API view
class ConcessionsView(APIView):
    def get(self, request):
        month_param = (request.query_params.get("month") or "").strip()

        if month_param:
            try:
                month = parse_month_param_or_default(month_param)
            except ValueError:
                return Response(
                    {"error": "Invalid month format. Use YYYY-MM"},
                    status=status.HTTP_400_BAD_REQUEST
                )
        else:
            month = (
                DtConcession.objects
                .filter(is_active=True)
                .aggregate(m=Max("month"))["m"]
            ) or default_dt_month()

        try:
            limit = int(request.query_params.get("limit", 50))
            offset = int(request.query_params.get("offset", 0))
        except ValueError:
            return Response(
                {"error": "limit/offset must be integers"},
                status=status.HTTP_400_BAD_REQUEST
            )

        limit = max(1, min(limit, 200))
        offset = max(0, offset)

        base_dt_sq = Subquery(
            DtMonthlyPrice.objects
            .filter(vmpp_id=OuterRef("vmpp_id"), month=month)
            .values("dt_price_pence")[:1],
            output_field=IntegerField(),
        )

        base_qs = (
            DtConcession.objects
            .filter(month=month, is_active=True)
            .select_related("vmpp")
            .annotate(dt_price_pence=base_dt_sq)
            .order_by("vmpp__nm")
        )

        total = base_qs.count()
        rows = base_qs[offset: offset + limit]

        items = []
        for r in rows:
            base_dt = r.dt_price_pence
            conc = r.price_pence
            uplift = (conc - base_dt) if (conc is not None and base_dt is not None) else 0

            items.append({
                "vppid": r.vmpp_id,
                "name": getattr(r.vmpp, "nm", None),
                "dt_base_price_pence": base_dt,
                "dt_base_price": pence_to_gbp(base_dt),
                "dt_concession_price_pence": conc,
                "dt_concession_price": pence_to_gbp(conc),
                "dt_uplift_pence": uplift,
            })

        next_offset = offset + limit if (offset + limit) < total else None
        prev_offset = offset - limit if (offset - limit) >= 0 else None

        payload = {
            "month": month,
            "count": total,
            "limit": limit,
            "offset": offset,
            "next_offset": next_offset,
            "prev_offset": prev_offset,
            "items": items,
        }

        serializer = ConcessionsResponseSerializer(data=payload)
        serializer.is_valid(raise_exception=True)
        return Response(serializer.data, status=status.HTTP_200_OK)




class VmppDtSeriesView(APIView):
    """
    GET /api/rp/vmpp/<vppid>/dt-series?months=25

    Returns monthly DT price, concession overlay, effective price, uplift,
    plus summary stats for the window.
    """

    def get(self, request, vppid: str):
        # clamp months
        try:
            months = int(request.query_params.get("months", 25))
        except ValueError:
            return Response({"error": "months must be an integer"}, status=status.HTTP_400_BAD_REQUEST)
        months = max(1, min(months, 60))

        # confirm VMPP exists
        try:
            Vmpp.objects.only("vppid").get(vppid=vppid)
        except Vmpp.DoesNotExist:
            return Response({"error": "VPPID not found"}, status=status.HTTP_404_NOT_FOUND)

        # anchor month: current month if present, else latest available
        month_end = default_dt_month()

        start_month = month_end - relativedelta(months=months - 1)

        rows = list(
            DtMonthlyPrice.objects
            .filter(vmpp_id=vppid, month__gte=start_month, month__lte=month_end)
            .order_by("month")
            .values("month", "dt_price_pence", "concession_price_pence")
        )

        points = []
        concession_months = 0
        last_concession_month = None
        peak_uplift = 0

        sum_dt = 0
        sum_eff = 0
        count_with_dt = 0

        for r in rows:
            dt_p = r["dt_price_pence"]
            conc_p = r["concession_price_pence"]
            is_conc = conc_p is not None

            eff = conc_p if is_conc else dt_p
            uplift = (eff - dt_p) if (eff is not None and dt_p is not None) else None

            points.append({
                "month": r["month"],
                "dt_price_pence": dt_p,
                "concession_price_pence": conc_p,
                "effective_price_pence": eff,
                "uplift_pence": uplift if uplift is not None else 0,
                "is_concession": is_conc,
            })

            if dt_p is not None:
                sum_dt += int(dt_p)
                count_with_dt += 1

            if eff is not None:
                sum_eff += int(eff)

            if is_conc:
                concession_months += 1
                last_concession_month = r["month"]
                if uplift is not None and uplift > peak_uplift:
                    peak_uplift = uplift

        months_with_data = len(rows)
        pct = (concession_months / months_with_data * 100.0) if months_with_data else 0.0

        avg_dt = (sum_dt // count_with_dt) if count_with_dt else None
        avg_eff = (sum_eff // months_with_data) if months_with_data else None

        # v1 volatility score: proportion of months with concessions (0..1)
        volatility_score = (concession_months / months_with_data) if months_with_data else 0.0

        payload = {
            "vppid": vppid,
            "months": months,
            "month_end": month_end,
            "points": points,
            "stats": {
                "window_months": months,
                "months_with_data": months_with_data,
                "avg_dt_price_pence": avg_dt,
                "avg_effective_price_pence": avg_eff,
                "concession_months": concession_months,
                "pct_months_concession": round(pct, 2),
                "peak_uplift_pence": int(peak_uplift),
                "last_concession_month": last_concession_month,
                "volatility_score": round(volatility_score, 4),
            },
        }

        serializer = DtSeriesResponseSerializer(data=payload)
        serializer.is_valid(raise_exception=True)
        return Response(serializer.data, status=status.HTTP_200_OK)


