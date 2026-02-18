from django.db import models


class StgBase(models.Model):
    source_file = models.CharField(max_length=255)
    sheet_name = models.CharField(max_length=120)
    row_num = models.IntegerField()
    raw = models.JSONField()
    imported_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        abstract = True
        indexes = [models.Index(fields=["source_file", "sheet_name"])]


class StgDtInfo(StgBase):
    vppid = models.CharField(max_length=64, null=True, blank=True, db_index=True)
    price_raw = models.CharField(max_length=64, null=True, blank=True)

    class Meta:
        db_table = "stg_dt_info"


class StgVmpp(StgBase):
    vppid = models.CharField(max_length=64, null=True, blank=True, db_index=True)
    vpid = models.CharField(max_length=64, null=True, blank=True)

    class Meta:
        db_table = "stg_vmpp"


class StgAmppType(StgBase):
    appid = models.CharField(max_length=64, null=True, blank=True, db_index=True)
    vppid = models.CharField(max_length=64, null=True, blank=True, db_index=True)
    apid = models.CharField(max_length=64, null=True, blank=True, db_index=True)
    legal_catcd = models.CharField(max_length=4, null=True, blank=True)

    class Meta:
        db_table = "stg_ampp_type"


class StgPriceInfoType(StgBase):
    appid = models.CharField(max_length=64, null=True, blank=True, db_index=True)
    price_raw = models.CharField(max_length=64, null=True, blank=True)
    pricedt = models.DateField(null=True, blank=True)

    class Meta:
        db_table = "stg_price_info_type"


class StgAmpType(StgBase):
    apid = models.CharField(max_length=64, null=True, blank=True, db_index=True)
    suppcd = models.CharField(max_length=64, null=True, blank=True, db_index=True)

    class Meta:
        db_table = "stg_amp_type"


class StgSupplier(StgBase):
    cd = models.CharField(max_length=64, null=True, blank=True, db_index=True)
    desc = models.CharField(max_length=255, null=True, blank=True)

    class Meta:
        db_table = "stg_supplier"

class StgGtin(StgBase):
    amppid = models.CharField(max_length=64, null=True, blank=True, db_index=True)
    gtin = models.CharField(max_length=20, null=True, blank=True, db_index=True)
    startdt = models.DateField(null=True, blank=True)
    enddt = models.DateField(null=True, blank=True)

    class Meta:
        db_table = "stg_gtin"
        indexes = [
            models.Index(fields=["amppid"]),
            models.Index(fields=["gtin"]),
        ]


class StgDtInfoMonthly(StgBase):
    vppid = models.CharField(max_length=64, null=True, blank=True, db_index=True)

    # Force-populated month for the upload (YYYY-MM-01)
    dt_month = models.DateField(db_index=True)

    price_raw = models.CharField(max_length=64, null=True, blank=True)

    class Meta:
        db_table = "stg_dt_info_monthly"
        indexes = [
            models.Index(fields=["vppid", "dt_month"]),
            models.Index(fields=["dt_month"]),
        ]
