from django.shortcuts import render

from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework import status

from dmd.models import Vmpp
from dmd.services.residual import get_top5_for_vppid


class Top5ResidualView(APIView):

    def get(self, request):
        vppid = request.query_params.get("vppid")
        if not vppid:
            return Response(
                {"error": "vppid parameter required"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            vmpp = Vmpp.objects.select_related("dtinfo").get(vppid=vppid)
        except Vmpp.DoesNotExist:
            return Response(
                {"error": "VPPID not found"},
                status=status.HTTP_404_NOT_FOUND,
            )

        top5 = get_top5_for_vppid(vppid)

        return Response({
            "listing": {
                "vppid": vmpp.vppid,
                "name": vmpp.nm,
                "dt": getattr(vmpp.dtinfo, "dt", None),
                "pay_catcd": getattr(vmpp.dtinfo, "pay_catcd", None),
                "dt_price": getattr(vmpp.dtinfo, "price", None),
            },
            "top5": [
                {
                    "appid": r.appid,
                    "product_name": r.product_name,
                    "supplier": r.supplier_name,
                    "purchase_price": r.purchase_price,
                    "residual_profit_per_pack": r.residual_profit,
                }
                for r in top5
            ]
        })

