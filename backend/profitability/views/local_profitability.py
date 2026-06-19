from rest_framework.response import Response
from rest_framework.views import APIView

from profitability.services.local_profitability import get_local_top20_profitability


class LocalProfitabilityApiView(APIView):
    def get(self, request, *args, **kwargs):
        postcode = request.GET.get("postcode")
        month = request.GET.get("month")

        data = get_local_top20_profitability(
            postcode=postcode,
            month=month,
        )
        return Response(data)