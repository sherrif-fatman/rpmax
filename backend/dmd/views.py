from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework import status

from dmd.models import Vmpp
from dmd.serializers import Top5ResponseSerializer
from dmd.services.residual import get_top5_for_vppid


class Top5ResidualView(APIView):
    def get(self, request, vppid: str):
        try:
            vmpp = Vmpp.objects.select_related("dtinfo").get(vppid=vppid)
        except Vmpp.DoesNotExist:
            return Response({"error": "VPPID not found"}, status=status.HTTP_404_NOT_FOUND)

        qs = get_top5_for_vppid(vppid=vppid, limit=5)

        payload = {
            "listing": {
                "vppid": vmpp.vppid,
                "name": getattr(vmpp, "nm", None),
                "dt": getattr(vmpp.dtinfo, "dt", None) if hasattr(vmpp, "dtinfo") else None,
                "pay_catcd": getattr(vmpp.dtinfo, "pay_catcd", None) if hasattr(vmpp, "dtinfo") else None,
                "dt_price": getattr(vmpp.dtinfo, "price", None) if hasattr(vmpp, "dtinfo") else None,
            },
            "top5": [
                {
                    "appid": row.appid,
                    "product_name": row.product_name,
                    "supplier": row.supplier_name,
                    "purchase_price": row.purchase_price,
                    "residual_profit_per_pack": row.residual_profit_per_pack,
                }
                for row in qs
            ],
        }

        serializer = Top5ResponseSerializer(data=payload)
        serializer.is_valid(raise_exception=True)
        return Response(serializer.data, status=status.HTTP_200_OK)


