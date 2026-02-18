from django.db import models


class Supplier(models.Model):
    cd = models.CharField(max_length=64, primary_key=True)
    desc = models.CharField(max_length=255, null=True, blank=True)

    class Meta:
        db_table = "dmd_supplier"


class Amp(models.Model):
    apid = models.CharField(max_length=64, primary_key=True)
    supplier = models.ForeignKey(Supplier, to_field="cd", db_column="suppcd",
                                 on_delete=models.PROTECT, related_name="amps")

    class Meta:
        db_table = "dmd_amp"
        indexes = [models.Index(fields=["supplier"])]


class Vmpp(models.Model):
    vppid = models.CharField(max_length=64, primary_key=True)
    nm = models.TextField(null=True, blank=True)
    abbrevnm = models.TextField(null=True, blank=True)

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
        source = models.CharField(max_length=64, blank=True, null=True)  # optional
        published_date = models.DateField(blank=True, null=True)         # optional
        created_at = models.DateTimeField(auto_now_add=True)

        class Meta:
            db_table = "dmd_dt_concession"
            constraints = [
                models.UniqueConstraint(fields=["vmpp", "month"], name="uniq_concession_vmpp_month")
            ]
            indexes = [
                models.Index(fields=["month", "vmpp"]),
            ]