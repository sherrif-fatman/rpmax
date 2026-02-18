#this is the query to calculate residual profit seperated from the serializer

from django.db.models import F, DecimalField, ExpressionWrapper, QuerySet
from dmd.models import Ampp


from datetime import date
from django.db.models import (
    DecimalField,
    ExpressionWrapper,
    F,
    OuterRef,
    QuerySet,
    Subquery,
)
from django.db.models.functions import Coalesce

from dmd.models.maindb import Ampp, DtConcession  # adjust import if Ampp is elsewhere


def first_of_month(d: date) -> date:
    return date(d.year, d.month, 1)


def get_top5_for_vppid(vppid: str, limit: int = 5, month: date | None = None) -> QuerySet[Ampp]:
    if month is None:
        month = date.today()
    m = first_of_month(month)

    concession_price_sq = Subquery(
        DtConcession.objects
        .filter(month=m, vmpp_id=OuterRef("vmpp_id"))
        .values("price")[:1]
    )

    effective_dt_expr = Coalesce(concession_price_sq, F("vmpp__dtinfo__price"))

    return (
        Ampp.objects
        .filter(vmpp_id=vppid)
        .select_related("vmpp", "amp__supplier", "price", "vmpp__dtinfo")
        .annotate(
            # base values (pence)
            dt_price=F("vmpp__dtinfo__price"),
            purchase_price=F("price__price"),

            # ✅ concession-aware DT price (pence)
            effective_dt_price=effective_dt_expr,

            # ✅ concession-aware residual
            residual_profit_per_pack=ExpressionWrapper(
                effective_dt_expr - F("price__price"),
                output_field=DecimalField(max_digits=14, decimal_places=4),
            ),

            supplier_name=F("amp__supplier__desc"),
            product_name=F("nm"),
        )
        .filter(
            dt_price__isnull=False,
            purchase_price__isnull=False,
            purchase_price__gt=0,
        )
        .order_by("-residual_profit_per_pack")[:limit]
    )


def get_top30_global(limit: int = 30) -> QuerySet[Ampp]:
    return (
        Ampp.objects
        .select_related("vmpp", "amp__supplier", "price", "vmpp__dtinfo")
        .annotate(
            vppid=F("vmpp_id"),
            listing_name=F("vmpp__nm"),

            dt_price=F("vmpp__dtinfo__price"),
            purchase_price=F("price__price"),

            residual_profit_per_pack=ExpressionWrapper(
                F("vmpp__dtinfo__price") - F("price__price"),
                output_field=DecimalField(max_digits=14, decimal_places=4),
            ),

            supplier_name=F("amp__supplier__desc"),
            product_name=F("nm"),
        )
        .filter(dt_price__isnull=False, purchase_price__isnull=False, purchase_price__gt=0)
        .order_by("-residual_profit_per_pack")[:limit]
    )