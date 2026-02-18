from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework import status

from dmd.models import Vmpp
from datetime import date, datetime
from dmd.serializers import Top5ResponseSerializer
from dmd.serializers import Top30ResponseSerializer
from dmd.serializers import DtPriceHistoryResponseSerializer
from dmd.services.residual import get_top5_for_vppid, get_top30_global
from datetime import date
from dmd.services.concessions import get_concessions_map
#from dmd.services.concessions import get_concession_price_pence --- could be redundant now
from dmd.models.maindb import DtConcession, Vmpp
from dmd.serializers import ConcessionsResponseSerializer
from decimal import Decimal, ROUND_HALF_UP
from datetime import date
from dateutil.relativedelta import relativedelta
from dmd.models import DtPriceHistory
from dmd.services.residual import get_top30_global 


PENCE = Decimal("100")
TWOPLACES = Decimal("0.01")

def pence_to_gbp(v):
    """
    v may be int/Decimal/str/None representing pence.
    Returns Decimal pounds to 2dp, or None.
    """
    if v is None:
        return None
    d = Decimal(str(v))
    return (d / PENCE).quantize(TWOPLACES, rounding=ROUND_HALF_UP)


class Top5ResidualView(APIView):
    def get(self, request, vppid: str):
        try:
            vmpp = Vmpp.objects.select_related("dtinfo").get(vppid=vppid)
        except Vmpp.DoesNotExist:
            return Response({"error": "VPPID not found"}, status=status.HTTP_404_NOT_FOUND)

        qs = get_top5_for_vppid(vppid=vppid, limit=5, month=date.today())


        base_dt = getattr(vmpp.dtinfo, "price", None) if hasattr(vmpp, "dtinfo") else None

        # concession overlay (pence) - reuse the map helper
        conc_map = get_concessions_map([str(vmpp.vppid)], month=date.today())
        conc_pence = conc_map.get(str(vmpp.vppid))
        effective_dt = conc_pence if conc_pence is not None else base_dt
        uplift = (effective_dt - base_dt) if (effective_dt is not None and base_dt is not None) else 0

        payload = {
            "listing": {
                "vppid": vmpp.vppid,
                "name": getattr(vmpp, "nm", None),
                "dt": getattr(vmpp.dtinfo, "dt", None) if hasattr(vmpp, "dtinfo") else None,
                "pay_catcd": getattr(vmpp.dtinfo, "pay_catcd", None) if hasattr(vmpp, "dtinfo") else None,

                # existing (backwards compatible)
                "dt_price_pence": base_dt,
                "dt_price": pence_to_gbp(base_dt),

                # overlay fields
                "dt_base_price_pence": base_dt,
                "dt_effective_price_pence": effective_dt,
                "dt_effective_price": pence_to_gbp(effective_dt),
                "is_concession": conc_pence is not None,
                "dt_uplift_pence": uplift,
            },
            "top5": [
                {
                    "appid": row.appid,
                    "gtin": row.gtin,
                    "product_name": row.product_name,
                    "supplier": row.supplier_name,

                    "purchase_price_pence": row.purchase_price,
                    "residual_profit_per_pack_pence": row.residual_profit_per_pack,

                    "purchase_price": pence_to_gbp(row.purchase_price),
                    "residual_profit_per_pack": pence_to_gbp(row.residual_profit_per_pack),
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

        qs = (
            Vmpp.objects
            .filter(dtinfo__isnull=False)     # only items in Drug Tariff
            .filter(ampps__isnull=False)      # only VMPPs that have at least one kept AMPP (0001-0003)
        )

        if q:
            qs = qs.filter(nm__icontains=q)

        qs = (
            qs.exclude(nm__isnull=True)
              .exclude(nm__exact="")
              .order_by("nm")
              .values("vppid", "nm")
              .distinct()[:limit]
        )

        data = [{"vppid": r["vppid"], "label": r["nm"]} for r in qs]
        return Response(data, status=status.HTTP_200_OK)

class VmppDtHistoryView(APIView):
    def get(self, request, vppid: str):
        months = int(request.query_params.get("months", 12))
        months = max(1, min(months, 60))

        # Confirm VMPP exists (consistent with your Top5 view)
        try:
            Vmpp.objects.only("vppid").get(vppid=vppid)
        except Vmpp.DoesNotExist:
            return Response({"error": "VPPID not found"}, status=status.HTTP_404_NOT_FOUND)

        start_month = date.today().replace(day=1) - relativedelta(months=months - 1)

        # Pull only what we need
        rows = (
            DtPriceHistory.objects
            .filter(vmpp_id=vppid, dt_month__gte=start_month)
            .order_by("dt_month")
            .values("dt_month", "dt_price_pence")
        )

        payload = {
            "vppid": vppid,
            "months": months,
            "points": [{"month": r["dt_month"], "price_pence": r["dt_price_pence"]} for r in rows],
        }

        serializer = DtPriceHistoryResponseSerializer(data=payload)
        serializer.is_valid(raise_exception=True)
        return Response(serializer.data, status=status.HTTP_200_OK)
    
    

    def pounds_to_pence(v):
        if v is None:
            return None
        return int((Decimal(v) * PENCE).quantize(Decimal("1"), rounding=ROUND_HALF_UP))



class Top30ResidualView(APIView):
    def get(self, request):
        limit = int(request.query_params.get("limit", 30))
        limit = max(1, min(limit, 100))

        qs = list(get_top30_global(limit=limit))  # ensure we can iterate twice safely

        # ---- concession overlay (batch) ----
        vppids = [str(row.vmpp_id) for row in qs if getattr(row, "vmpp_id", None) is not None]
        conc_map = get_concessions_map(vppids=vppids, month=date.today())
        # -----------------------------------

        items = []
        for row in qs:
            vppid = str(row.vmpp_id)
            base_dt = getattr(row, "dt_price", None)
            effective_dt = conc_map.get(vppid, base_dt)
            is_conc = vppid in conc_map
            uplift = (effective_dt - base_dt) if (effective_dt is not None and base_dt is not None) else 0


            items.append({
                "vppid": row.vmpp_id,
                "listing_name": getattr(row.vmpp, "nm", None),

                "appid": row.appid,
                "gtin": getattr(row, "gtin", None),
                "product_name": getattr(row, "product_name", None),
                "supplier": getattr(row, "supplier_name", None),

                # base DT fields (unchanged / backwards compatible)
                "dt_price_pence": base_dt,
                "dt_price": pence_to_gbp(base_dt),

                # ✅ concession overlay fields
                "dt_base_price_pence": base_dt,
                "dt_effective_price_pence": effective_dt,
                "dt_effective_price": pence_to_gbp(effective_dt),
                "is_concession": is_conc,
                "dt_uplift_pence": uplift,

                # purchase + residual unchanged
                "purchase_price_pence": getattr(row, "purchase_price", None),
                "residual_profit_per_pack_pence": getattr(row, "residual_profit_per_pack", None),
                "purchase_price": pence_to_gbp(getattr(row, "purchase_price", None)),
                "residual_profit_per_pack": pence_to_gbp(getattr(row, "residual_profit_per_pack", None)),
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
        # Optional ?month=2026-02
        month_param = request.query_params.get("month")

        if month_param:
            try:
                dt = datetime.strptime(month_param, "%Y-%m")
                month = date(dt.year, dt.month, 1)
            except ValueError:
                return Response(
                    {"error": "Invalid month format. Use YYYY-MM"},
                    status=status.HTTP_400_BAD_REQUEST,
                )
        else:
            today = date.today()
            month = date(today.year, today.month, 1)

        # Pagination params
        try:
            limit = int(request.query_params.get("limit", 50))
        except ValueError:
            return Response({"error": "limit must be an integer"}, status=status.HTTP_400_BAD_REQUEST)

        try:
            offset = int(request.query_params.get("offset", 0))
        except ValueError:
            return Response({"error": "offset must be an integer"}, status=status.HTTP_400_BAD_REQUEST)

        limit = max(1, min(limit, 200))
        offset = max(0, offset)

        base_qs = (
            DtConcession.objects
            .filter(month=month)
            .select_related("vmpp__dtinfo")
            .order_by("vmpp__nm")
        )

        total = base_qs.count()
        concessions = base_qs[offset: offset + limit]

        items = []
        for conc in concessions:
            vmpp = conc.vmpp
            base_dt = getattr(vmpp.dtinfo, "price", None) if hasattr(vmpp, "dtinfo") else None
            concession_pence = int(conc.price)

            uplift = (concession_pence - base_dt) if (base_dt is not None) else 0

            items.append({
                "vppid": vmpp.vppid,
                "name": getattr(vmpp, "nm", None),

                "dt_base_price_pence": base_dt,
                "dt_base_price": pence_to_gbp(base_dt),

                "dt_concession_price_pence": concession_pence,
                "dt_concession_price": pence_to_gbp(concession_pence),

                "dt_uplift_pence": uplift,
            })

        next_offset = offset + limit if (offset + limit) < total else None
        prev_offset = offset - limit if (offset - limit) >= 0 else None

        payload = {
            "month": month,
            "count": total,          # ✅ total for that month
            "limit": limit,
            "offset": offset,
            "next_offset": next_offset,
            "prev_offset": prev_offset,
            "items": items,
        }

        serializer = ConcessionsResponseSerializer(data=payload)
        serializer.is_valid(raise_exception=True)
        return Response(serializer.data, status=status.HTTP_200_OK)

