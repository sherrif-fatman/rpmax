from django.db.models import F, DecimalField, ExpressionWrapper
from dmd.models import Ampp


def get_top5_for_vppid(vppid: str):
    qs = (
        Ampp.objects
        .filter(vmpp_id=vppid)
        .select_related("vmpp", "amp__supplier", "price", "vmpp__dtinfo")
        .annotate(
            dt_price=F("vmpp__dtinfo__price"),
            purchase_price=F("price__price"),
            residual_profit=ExpressionWrapper(
                F("vmpp__dtinfo__price") - F("price__price"),
                output_field=DecimalField(max_digits=14, decimal_places=4),
            ),
            supplier_name=F("amp__supplier__desc"),
            product_name=F("nm"),
        )
        .filter(dt_price__isnull=False, purchase_price__isnull=False)
        .order_by("-residual_profit")[:5]
    )

    return qs