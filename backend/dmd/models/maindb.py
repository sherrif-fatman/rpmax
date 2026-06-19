#docker compose exec backend python manage.py makemigrations   
#docker compose exec backend python manage.py migrate


from django.db import models


class Supplier(models.Model):
    cd = models.CharField(max_length=64, primary_key=True)
    desc = models.CharField(max_length=255, null=True, blank=True)

    class Meta:
        db_table = "dmd_supplier"


class Amp(models.Model):
    apid = models.CharField(max_length=64, primary_key=True)
    supplier = models.ForeignKey(
        Supplier,
        to_field="cd",
        db_column="suppcd",
        on_delete=models.PROTECT,
        related_name="amps",
    )

    class Meta:
        db_table = "dmd_amp"
        indexes = [models.Index(fields=["supplier"])]


class Vmpp(models.Model):
    vppid = models.CharField(max_length=64, primary_key=True)
    vpid = models.CharField(max_length=64, null=True, blank=True, db_index=True)
    nm = models.TextField(null=True, blank=True)
    abbrevnm = models.TextField(null=True, blank=True)
    pack_size = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        null=True,
        blank=True
    )

    class Meta:
        db_table = "dmd_vmpp"


class DtInfo(models.Model):
    # 1:1 with VMPP where present; use VPPID as PK for fast join
    vmpp = models.OneToOneField(Vmpp, to_field="vppid", db_column="vppid",
                                on_delete=models.CASCADE, primary_key=True)
    price = models.DecimalField(max_digits=14, decimal_places=4, null=True, blank=True)
    pay_catcd = models.CharField(max_length=64, null=True, blank=True)    # DtInfo.PAY_CATCD
    dt = models.CharField(max_length=64, null=True, blank=True)           # DtInfo.DT

    class Meta:
        db_table = "dmd_dt_info"


class Ampp(models.Model):
    appid = models.CharField(max_length=64, primary_key=True)
    vmpp = models.ForeignKey(Vmpp, to_field="vppid", db_column="vppid",
                             on_delete=models.PROTECT, related_name="ampps")
    amp = models.ForeignKey(Amp, to_field="apid", db_column="apid",
                            on_delete=models.PROTECT, related_name="ampps")

    nm = models.TextField(null=True, blank=True)
    abbrevnm = models.TextField(null=True, blank=True)
    gtin = models.CharField(max_length=20, null=True, blank=True, db_index=True)
    spec_contcd = models.CharField(max_length=4, null=True, blank=True)

    # ✅ add this
    legal_catcd = models.CharField(max_length=4, null=True, blank=True, db_index=True)
    # or IntegerField if you prefer numeric comparisons:
    # legal_catcd = models.PositiveSmallIntegerField(null=True, blank=True, db_index=True)

    class Meta:
        db_table = "dmd_ampp"
        indexes = [
            models.Index(fields=["vmpp"]),
            models.Index(fields=["amp"]),
            models.Index(fields=["gtin"]),
            models.Index(fields=["legal_catcd"]),  # optional because db_index=True already does it
        ]



class Price(models.Model):
    # Given your 1:1 shape, we can enforce 1:1 with Ampp using PK=appid
    ampp = models.OneToOneField(Ampp, to_field="appid", db_column="appid",
                                on_delete=models.CASCADE, primary_key=True)
    price = models.DecimalField(max_digits=14, decimal_places=4, null=True, blank=True)
    pricedt = models.DateField(null=True, blank=True)

    class Meta:
        db_table = "dmd_price"


class DtPriceHistory(models.Model):
    vmpp = models.ForeignKey(
        "Vmpp",
        to_field="vppid",
        db_column="vppid",
        on_delete=models.CASCADE,
        related_name="dt_history",
    )

    # Reporting month (Drug Tariff month edition), always YYYY-MM-01
    dt_month = models.DateField(db_index=True)

    # Use int pence to match your API style (rounding from DT decimals is fine for charts)
    dt_price_pence = models.PositiveIntegerField()

    # Optional: keep the higher precision value if you want (recommended)
    dt_price = models.DecimalField(max_digits=14, decimal_places=4, null=True, blank=True)

    imported_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "rp_dt_price_history"
        constraints = [
            models.UniqueConstraint(fields=["vmpp", "dt_month"], name="uniq_vmpp_dtmonth"),
        ]
        indexes = [
            models.Index(fields=["vmpp", "-dt_month"]),
            models.Index(fields=["-dt_month"]),
        ]

class DtConcession(models.Model):
    vmpp = models.ForeignKey(
        Vmpp, to_field="vppid", db_column="vppid",
        on_delete=models.CASCADE, related_name="concessions"
    )
    month = models.DateField()  # e.g. 2026-02-01
    price = models.DecimalField(max_digits=14, decimal_places=4)
    price_pence = models.IntegerField(null=True, blank=True)
    source = models.CharField(max_length=64, blank=True, null=True)
    published_date = models.DateField(blank=True, null=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "dmd_dt_concession"
        constraints = [
            models.UniqueConstraint(fields=["vmpp", "month"], name="uniq_concession_vmpp_month")
        ]
        indexes = [
            models.Index(fields=["month", "vmpp"]),
            models.Index(fields=["month", "is_active"]),
        ]

# rpax/backend/dnd/models/maindb.py for historical pricing data


class DtMonthlyPrice(models.Model):
    vmpp = models.ForeignKey(
        "Vmpp",
        to_field="vppid",          # IMPORTANT: join using vppid string
        db_column="vppid",
        on_delete=models.CASCADE,
        related_name="dt_months",
    )

    month = models.DateField()  # YYYY-MM-01

    dt_price_pence = models.IntegerField()
    concession_price_pence = models.IntegerField(null=True, blank=True)

    # store both a short code and the original label (optional but handy)
    tariff_category_code = models.CharField(max_length=2, null=True, blank=True)  # A/C/M/H
    tariff_category_label = models.CharField(max_length=64, null=True, blank=True)

    source = models.CharField(max_length=64, default="openprescribing", blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["vmpp", "month"], name="uq_dtmonthly_vmpp_month"),
        ]
        indexes = [
            models.Index(fields=["month"], name="idx_dtmonthly_month"),
            models.Index(fields=["vmpp", "-month"], name="idx_dtmonthly_vmpp_month_desc"),
            models.Index(fields=["month", "concession_price_pence"], name="idx_dtmonthly_month_conc"),
        ]

    def __str__(self) -> str:
        return f"{self.vmpp_id} {self.month}"
    

#analytical models for data from open prescribing for regional trend application - DEPR

# class BnfPresentation(models.Model):
#     bnf_code = models.CharField(max_length=15, primary_key=True)

#     presentation_name = models.CharField(max_length=255, blank=True, default="")
#     pack_description = models.CharField(max_length=255, blank=True, default="")
#     source = models.CharField(max_length=64, default="drug_tariff", blank=True)

#     created_at = models.DateTimeField(auto_now_add=True)
#     updated_at = models.DateTimeField(auto_now=True)

#     def __str__(self) -> str:
#         return self.bnf_code


# class TariffItem2(models.Model):
#     """
#     Bridge table: BNF -> VPPID (many VPPIDs per BNF allowed)
#     New table name to avoid legacy PK problems.
#     """
#     bnf = models.ForeignKey(
#         "BnfPresentation",
#         to_field="bnf_code",
#         db_column="bnf_code",
#         on_delete=models.CASCADE,
#         related_name="bnf_vmpps",
#         null=True,   # TEMP for first migration only
#         blank=True,  # TEMP
#     )

#     vmpp = models.ForeignKey(
#         "Vmpp",
#         to_field="vppid",
#         db_column="vppid",
#         on_delete=models.CASCADE,
#         related_name="bnf_links",
#         null=True,   # TEMP for first migration only
#         blank=True,  # TEMP
#     )

#     source = models.CharField(max_length=64, default="drug_tariff", blank=True)
#     created_at = models.DateTimeField(auto_now_add=True)

#     class Meta:
#         db_table = "dmd_tariffitem2"
#         constraints = [
#             models.UniqueConstraint(fields=["bnf", "vmpp"], name="uq_tariffitem2_bnf_vmpp"),
#         ]
#         indexes = [
#             models.Index(fields=["bnf"], name="idx_tariffitem2_bnf"),
#             models.Index(fields=["vmpp"], name="idx_tariffitem2_vppid"),
#         ]

#     def __str__(self) -> str:
#         return f"{self.bnf_id} -> {self.vmpp_id}"


# class OpPrescribingMonthly(models.Model):
#     """
#     Fact table: BNF-level usage/cost by org + month.
#     """
#     bnf = models.ForeignKey(
#         "BnfPresentation",
#         to_field="bnf_code",
#         db_column="bnf_code",
#         on_delete=models.CASCADE,
#         related_name="op_months",
#         null=True,   # TEMP for first migration only
#         blank=True,  # TEMP
#     )

#     org_type = models.CharField(max_length=16)   # "icb"
#     org_code = models.CharField(max_length=16)   # ICB code
#     month = models.DateField()

#     items = models.IntegerField()
#     quantity = models.FloatField()
#     actual_cost_pence = models.BigIntegerField(null=True, blank=True)
#     row_name = models.CharField(max_length=64, blank=True, default="")

#     created_at = models.DateTimeField(auto_now_add=True)
#     updated_at = models.DateTimeField(auto_now=True)

#     class Meta:
#         constraints = [
#             models.UniqueConstraint(fields=["bnf", "org_type", "org_code", "month"], name="uq_opm2_bnf_org_month"),
#         ]
#         indexes = [
#             models.Index(fields=["month"], name="idx_opm2_month"),
#             models.Index(fields=["org_type", "org_code", "-month"], name="idx_opm2_org_month_desc"),
#             models.Index(fields=["bnf", "-month"], name="idx_opm2_bnf_month_desc"),
#             models.Index(fields=["org_type", "org_code", "bnf"], name="idx_opm2_org_bnf"),
#         ]

#     def __str__(self) -> str:
#         return f"{self.org_type}:{self.org_code} {self.month} {self.bnf_id}"