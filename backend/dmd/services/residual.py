#this is the query to calculate residual profit seperated from the serializer

from datetime import date
from django.db.models import (
    DecimalField,
    ExpressionWrapper,
    F,
    IntegerField,
    OuterRef,
    QuerySet,
    Subquery,
    Value,
)
from django.db.models.functions import Cast, Coalesce
from dmd.models.maindb import Ampp, DtMonthlyPrice, DtConcession


def first_of_month(d: date) -> date:
    return date(d.year, d.month, 1)


def first_of_month(d: date) -> date:
    return date(d.year, d.month, 1)


def get_top5_for_vppid(vppid: str, limit: int = 5, month: date | None = None) -> QuerySet[Ampp]:
    if month is None:
        month = date.today().replace(day=1)
    m = first_of_month(month)

    dt_row = (
        DtMonthlyPrice.objects
        .filter(month=m, vmpp_id=OuterRef("vmpp_id"))
        .order_by()
    )

    conc_row = (
        DtConcession.objects
        .filter(month=m, vmpp_id=OuterRef("vmpp_id"), is_active=True)
        .order_by()
    )

    dt_price_sq = Subquery(dt_row.values("dt_price_pence")[:1])
    conc_price_sq = Subquery(conc_row.values("price_pence")[:1])
    cat_code_sq = Subquery(dt_row.values("tariff_category_code")[:1])

    effective_dt_expr = Coalesce(conc_price_sq, dt_price_sq)

    purchase_price_pence_expr = Cast(
        ExpressionWrapper(F("price__price") * Value(100), output_field=DecimalField(max_digits=14, decimal_places=2)),
        output_field=IntegerField(),
    )

    return (
        Ampp.objects
        .filter(vmpp_id=vppid)
        .select_related("vmpp", "amp__supplier", "price")
        .annotate(
            dt_price=dt_price_sq,
            concession_price=conc_price_sq,
            effective_dt_price=effective_dt_expr,
            pay_catcd=cat_code_sq,
            purchase_price=F("price__price"),
            residual_profit_per_pack=ExpressionWrapper(
                effective_dt_expr - F("price__price"),
                output_field=DecimalField(max_digits=14, decimal_places=2),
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


def get_top30_global(limit: int = 30, month: date | None = None) -> QuerySet[Ampp]:
    if month is None:
        month = date.today().replace(day=1)

    m = first_of_month(month)

    dt_row = (
        DtMonthlyPrice.objects
        .filter(month=m, vmpp_id=OuterRef("vmpp_id"))
        .order_by()
    )

    conc_row = (
        DtConcession.objects
        .filter(month=m, vmpp_id=OuterRef("vmpp_id"), is_active=True)
        .order_by()
    )

    dt_price_sq = Subquery(
        dt_row.values("dt_price_pence")[:1],
        output_field=IntegerField(),
    )

    conc_price_sq = Subquery(
        conc_row.values("price_pence")[:1],
        output_field=IntegerField(),
    )

    cat_code_sq = Subquery(
        dt_row.values("tariff_category_code")[:1]
    )

    qs = (
        Ampp.objects
        .select_related("vmpp", "amp__supplier", "price")
        .annotate(
            vppid=F("vmpp_id"),
            listing_name=F("vmpp__nm"),

            dt_price=dt_price_sq,
            concession_price=conc_price_sq,
            effective_dt_price=Coalesce(
                conc_price_sq,
                dt_price_sq,
                output_field=IntegerField(),
            ),
            pay_catcd=cat_code_sq,

            purchase_price=F("price__price"),

            # price__price appears to already be stored in pence-style units,
            # so do NOT multiply by 100 here.
            purchase_price_pence=Cast(
                Coalesce(
                    F("price__price"),
                    Value(0),
                    output_field=DecimalField(max_digits=14, decimal_places=4),
                ),
                output_field=IntegerField(),
            ),

            supplier_name=F("amp__supplier__desc"),
            product_name=F("nm"),
        )
        .annotate(
            residual_profit_per_pack=ExpressionWrapper(
                F("effective_dt_price") - F("purchase_price_pence"),
                output_field=IntegerField(),
            ),
        )
        .filter(
            effective_dt_price__isnull=False,
            purchase_price__isnull=False,
            purchase_price__gt=0,
        )
        .exclude(amp__supplier__desc="Drug Tariff Special Order")
        .exclude(legal_catcd="0004")
        .order_by("-residual_profit_per_pack")
    )

    return qs[:limit]
