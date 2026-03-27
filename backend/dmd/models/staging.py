#docker compose run --rm web python manage.py makemigrations 
#docker compose run --rm web python manage.py migrate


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

# rpax/backend/dnd/models/staging.py for historical data

class StgDtMonthlyPrice(models.Model):
    # import metadata
    import_batch_id = models.UUIDField(db_index=True)
    source_filename = models.CharField(max_length=255, blank=True, default="")
    row_num = models.IntegerField()

    # raw payload (close to CSV)
    vmpp_id = models.CharField(max_length=32, db_index=True)  # VMPP_ID / vppid
    month = models.DateField(db_index=True)                   # normalized date (YYYY-MM-01)
    dt_price_pence = models.IntegerField()
    concession_price_pence = models.IntegerField(null=True, blank=True)
    tariff_category = models.CharField(max_length=64, blank=True, default="")
    vmpp_name = models.TextField(blank=True, default="")

    loaded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [
            models.Index(fields=["import_batch_id", "row_num"]),
            models.Index(fields=["vmpp_id", "month"]),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["import_batch_id", "row_num"],
                name="uq_stg_dtmonthly_batch_row",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.vmpp_id} {self.month} dt={self.dt_price_pence} conc={self.concession_price_pence}"
    

#staging table for data import from open prescribing API - DEPRECATED

# class OpPrescribingMonthlyStaging(models.Model):
#     """
#     Raw ingestion table for OpenPrescribing pulls.
#     Loaded first, validated, then upserted into OpPrescribingMonthly.
#     """
#     bnf_code = models.CharField(max_length=15)
#     org_type = models.CharField(max_length=16)
#     org_code = models.CharField(max_length=16)
#     month = models.DateField()

#     items = models.IntegerField()
#     quantity = models.FloatField()
#     actual_cost_pence = models.BigIntegerField(null=True, blank=True)
#     row_name = models.CharField(max_length=64, blank=True, default="")

#     ingestion_run_id = models.CharField(max_length=36, blank=True, default="")  # optional but useful
#     created_at = models.DateTimeField(auto_now_add=True)

#     class Meta:
#         indexes = [
#             models.Index(fields=["bnf_code"], name="idx_opms_bnf"),
#             models.Index(fields=["org_type", "org_code"], name="idx_opms_org"),
#             models.Index(fields=["month"], name="idx_opms_month"),
#             models.Index(fields=["ingestion_run_id"], name="idx_opms_run"),
#         ]

#staging table for addition of BNF Code and VPPID mapping
# class TariffItemStaging(models.Model):
#     ingestion_run_id = models.CharField(max_length=36, db_index=True)
#     row_num = models.IntegerField()

#     bnf_code = models.CharField(max_length=15, db_index=True)
#     vmpp_id = models.CharField(max_length=32, db_index=True)

#     created_at = models.DateTimeField(auto_now_add=True)

#     class Meta:
#         indexes = [
#             models.Index(fields=["ingestion_run_id"]),
#             models.Index(fields=["bnf_code"]),
#         ]
#         constraints = [
#             models.UniqueConstraint(
#                 fields=["ingestion_run_id", "row_num"],
#                 name="uq_tariffitemstg_run_row",
#             )
#         ]

#not possible to get concession data via an API so we scrape it from the publically published source
#NHSBSA use the descriptions which match the DMD and are used by RPMAX
#Match to VMPP and get VPIID then use this staging table to populate DtConcession(models.Model) in maindb.py


from django.db import models


class StgDtConcession(models.Model):
    MATCH_STATUS_CHOICES = [
        ("pending", "Pending"),
        ("matched", "Matched"),
        ("multiple", "Multiple Matches"),
        ("unmatched", "Unmatched"),
        ("ignored", "Ignored"),
        ("error", "Error"),
    ]

    # Tariff month the concession belongs to, always YYYY-MM-01
    month = models.DateField(db_index=True)

    # Date this concession update was published
    published_date = models.DateField(null=True, blank=True, db_index=True)

    # Raw scraped values
    raw_description = models.TextField()
    raw_price_text = models.CharField(max_length=32, null=True, blank=True)

    # Parsed values
    price = models.DecimalField(max_digits=14, decimal_places=4, null=True, blank=True)
    price_pence = models.IntegerField(null=True, blank=True)

    # Source tracking
    source = models.CharField(max_length=64, default="nhsbsa_web", blank=True)
    source_url = models.TextField(null=True, blank=True)
    raw_month_heading = models.CharField(max_length=64, null=True, blank=True)
    raw_block_heading = models.TextField(null=True, blank=True)

    # Match result
    matched_vppid = models.CharField(max_length=64, null=True, blank=True, db_index=True)
    match_status = models.CharField(
        max_length=16,
        choices=MATCH_STATUS_CHOICES,
        default="pending",
        db_index=True,
    )
    match_confidence = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    match_note = models.TextField(null=True, blank=True)

    # Import bookkeeping
    scrape_run_id = models.CharField(max_length=64, null=True, blank=True, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    promoted_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "stg_dt_concession"
        constraints = [
            models.UniqueConstraint(
                fields=["month", "published_date", "raw_description", "price_pence"],
                name="uq_stg_dt_conc_row"
            )
        ]
        indexes = [
            models.Index(fields=["month", "match_status"]),
            models.Index(fields=["published_date", "match_status"]),
            models.Index(fields=["matched_vppid", "month"]),
            models.Index(fields=["scrape_run_id"]),
        ]

        def __str__(self):
            return f"{self.month} | {self.raw_description[:80]}"