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

    class Meta:
        db_table = "dmd_ampp"
        indexes = [
            models.Index(fields=["vmpp"]),
            models.Index(fields=["amp"]),
        ]


class Price(models.Model):
    # Given your 1:1 shape, we can enforce 1:1 with Ampp using PK=appid
    ampp = models.OneToOneField(Ampp, to_field="appid", db_column="appid",
                                on_delete=models.CASCADE, primary_key=True)
    price = models.DecimalField(max_digits=14, decimal_places=4, null=True, blank=True)
    pricedt = models.DateField(null=True, blank=True)

    class Meta:
        db_table = "dmd_price"
