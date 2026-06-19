#handles complex data types from the models and converts into JSON for API end point.

from rest_framework import serializers


class ListingSerializer(serializers.Serializer):
    vppid = serializers.CharField()
    name = serializers.CharField(allow_null=True, required=False)

    # was CharField; change to DateField
    dt = serializers.DateField(allow_null=True, required=False)

    pay_catcd = serializers.CharField(allow_null=True, required=False)
    dt_price = serializers.DecimalField(max_digits=14, decimal_places=4, allow_null=True, required=False)

    dt_price_pence = serializers.IntegerField(allow_null=True, required=False)

    dt_base_price_pence = serializers.IntegerField(allow_null=True, required=False)
    dt_effective_price_pence = serializers.IntegerField(allow_null=True, required=False)
    dt_effective_price = serializers.DecimalField(max_digits=14, decimal_places=4, allow_null=True, required=False)
    is_concession = serializers.BooleanField(required=False)
    dt_uplift_pence = serializers.IntegerField(required=False)



class Top5ItemSerializer(serializers.Serializer):
    appid = serializers.CharField()
    gtin = serializers.CharField(allow_null=True, allow_blank=True, required=False)  
    product_name = serializers.CharField(allow_null=True, required=False)
    supplier = serializers.CharField(allow_null=True, required=False)
    purchase_price = serializers.DecimalField(max_digits=14, decimal_places=4, allow_null=True, required=False)
    residual_profit_per_pack = serializers.DecimalField(max_digits=14, decimal_places=4, allow_null=True, required=False)

    # ✅ numeric (pence)
    purchase_price_pence = serializers.IntegerField(allow_null=True, required=False)
    residual_profit_per_pack_pence = serializers.IntegerField(allow_null=True, required=False)


class Top5ResponseSerializer(serializers.Serializer):
    listing = ListingSerializer()
    top5 = Top5ItemSerializer(many=True)


class DtPriceHistoryPointSerializer(serializers.Serializer):
    month = serializers.DateField()
    price_pence = serializers.IntegerField()

class DtPriceHistoryResponseSerializer(serializers.Serializer):
    vppid = serializers.CharField()
    months = serializers.IntegerField()
    points = DtPriceHistoryPointSerializer(many=True)

class Top30ItemSerializer(serializers.Serializer):
    vppid = serializers.CharField()
    listing_name = serializers.CharField(allow_null=True, required=False)

    appid = serializers.CharField()
    product_name = serializers.CharField(allow_null=True, required=False)
    supplier = serializers.CharField(allow_null=True, required=False)
    gtin = serializers.CharField(allow_null=True, allow_blank=True, required=False)

    dt_price = serializers.DecimalField(max_digits=14, decimal_places=4, allow_null=True, required=False)
    dt_price_pence = serializers.IntegerField(allow_null=True, required=False)

    # ✅ concession overlay
    dt_base_price_pence = serializers.IntegerField(allow_null=True, required=False)
    dt_effective_price_pence = serializers.IntegerField(allow_null=True, required=False)
    dt_effective_price = serializers.DecimalField(max_digits=14, decimal_places=4, allow_null=True, required=False)
    is_concession = serializers.BooleanField(required=False)
    dt_uplift_pence = serializers.IntegerField(required=False)

    purchase_price = serializers.DecimalField(max_digits=14, decimal_places=4, allow_null=True, required=False)
    purchase_price_pence = serializers.IntegerField(allow_null=True, required=False)

    residual_profit_per_pack = serializers.DecimalField(max_digits=14, decimal_places=4, allow_null=True, required=False)
    residual_profit_per_pack_pence = serializers.IntegerField(allow_null=True, required=False)

class Top30ResponseSerializer(serializers.Serializer):
    limit = serializers.IntegerField()
    items = Top30ItemSerializer(many=True)


class ConcessionItemSerializer(serializers.Serializer):
    vppid = serializers.CharField()
    name = serializers.CharField(allow_null=True, required=False)

    dt_base_price_pence = serializers.IntegerField(allow_null=True)
    dt_base_price = serializers.DecimalField(max_digits=14, decimal_places=4, allow_null=True)

    dt_concession_price_pence = serializers.IntegerField()
    dt_concession_price = serializers.DecimalField(max_digits=14, decimal_places=4)

    dt_uplift_pence = serializers.IntegerField()


class ConcessionsResponseSerializer(serializers.Serializer):
    month = serializers.DateField()

    count = serializers.IntegerField()   # total items for that month

    limit = serializers.IntegerField()
    offset = serializers.IntegerField()

    next_offset = serializers.IntegerField(allow_null=True)
    prev_offset = serializers.IntegerField(allow_null=True)

    items = ConcessionItemSerializer(many=True)


#serializers for Drug Tarrif Insights


class DtSeriesPointSerializer(serializers.Serializer):
    month = serializers.DateField()

    dt_price_pence = serializers.IntegerField(allow_null=True)
    concession_price_pence = serializers.IntegerField(allow_null=True)

    effective_price_pence = serializers.IntegerField(allow_null=True)
    uplift_pence = serializers.IntegerField(allow_null=True)

    is_concession = serializers.BooleanField()


class DtSeriesStatsSerializer(serializers.Serializer):
    window_months = serializers.IntegerField()
    months_with_data = serializers.IntegerField()

    avg_dt_price_pence = serializers.IntegerField(allow_null=True)
    avg_effective_price_pence = serializers.IntegerField(allow_null=True)

    concession_months = serializers.IntegerField()
    pct_months_concession = serializers.FloatField()

    peak_uplift_pence = serializers.IntegerField()
    last_concession_month = serializers.DateField(allow_null=True)

    volatility_score = serializers.FloatField()


class DtSeriesResponseSerializer(serializers.Serializer):
    vppid = serializers.CharField()
    months = serializers.IntegerField()
    month_end = serializers.DateField()

    points = DtSeriesPointSerializer(many=True)
    stats = DtSeriesStatsSerializer()


#serilizers for national and local trend data


class ProductTrendRowSerializer(serializers.Serializer):
    snapshot_month = serializers.DateField()
    actual_cost = serializers.DecimalField(max_digits=18, decimal_places=2)
    items = serializers.DecimalField(max_digits=18, decimal_places=2)
    total_quantity = serializers.DecimalField(max_digits=18, decimal_places=2)


class ProductTrendResponseSerializer(serializers.Serializer):
    local = ProductTrendRowSerializer(many=True)
    national = ProductTrendRowSerializer(many=True)
