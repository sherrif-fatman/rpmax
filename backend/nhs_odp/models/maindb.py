from django.db import models

from .base import TimeStampedModel
from .metadata import OdpDataset, OdpResource
from .staging import OdpContractorImportBatch, OdpEpdAggregateImportBatch



class OdpContractorType(TimeStampedModel):
    name = models.CharField(max_length=100, unique=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class OdpRegion(TimeStampedModel):
    name = models.CharField(max_length=255, unique=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class OdpIntegratedCareBoard(TimeStampedModel):
    name = models.CharField(max_length=255, unique=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name

#Deprecated delete when safe to do so
# class OdpContractor(TimeStampedModel):
#     ods_code = models.CharField(max_length=50, unique=True)
#     name = models.CharField(max_length=255, blank=True)
#     status_text = models.CharField(max_length=100, blank=True)

#     contractor_type = models.ForeignKey(
#         OdpContractorType,
#         on_delete=models.SET_NULL,
#         null=True,
#         blank=True,
#         related_name="contractors",
#     )
#     region = models.ForeignKey(
#         OdpRegion,
#         on_delete=models.SET_NULL,
#         null=True,
#         blank=True,
#         related_name="contractors",
#     )
#     icb = models.ForeignKey(
#         OdpIntegratedCareBoard,
#         on_delete=models.SET_NULL,
#         null=True,
#         blank=True,
#         related_name="contractors",
#     )

#     address_line_1 = models.CharField(max_length=255, blank=True)
#     address_line_2 = models.CharField(max_length=255, blank=True)
#     address_line_3 = models.CharField(max_length=255, blank=True)
#     city = models.CharField(max_length=100, blank=True)
#     county = models.CharField(max_length=100, blank=True)
#     postcode = models.CharField(max_length=20, blank=True)

#     phone = models.CharField(max_length=50, blank=True)
#     email = models.EmailField(blank=True)

#     prescribing_group = models.CharField(max_length=255, blank=True)
#     is_active = models.BooleanField(default=True)

#     source_dataset = models.ForeignKey(
#         OdpDataset,
#         on_delete=models.SET_NULL,
#         null=True,
#         blank=True,
#         related_name="contractors",
#     )
#     source_resource = models.ForeignKey(
#         OdpResource,
#         on_delete=models.SET_NULL,
#         null=True,
#         blank=True,
#         related_name="contractors",
#     )
#     latest_import_batch = models.ForeignKey(
#         OdpContractorImportBatch,
#         on_delete=models.SET_NULL,
#         null=True,
#         blank=True,
#         related_name="promoted_contractors",
#     )

#     raw_row = models.JSONField(default=dict, blank=True)

#     class Meta:
#         ordering = ["name", "ods_code"]

#     def __str__(self):
#         return f"{self.ods_code} - {self.name}"


class OdpContractor(TimeStampedModel):
    ods_code = models.CharField(max_length=50, unique=True)
    name = models.CharField(max_length=255, blank=True)
    status_text = models.CharField(max_length=100, blank=True)

    contractor_type = models.ForeignKey(
        OdpContractorType,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="contractors",
    )
    region = models.ForeignKey(
        OdpRegion,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="contractors",
    )
    icb = models.ForeignKey(
        OdpIntegratedCareBoard,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="contractors",
    )

    address_line_1 = models.CharField(max_length=255, blank=True)
    address_line_2 = models.CharField(max_length=255, blank=True)
    address_line_3 = models.CharField(max_length=255, blank=True)
    city = models.CharField(max_length=100, blank=True)
    county = models.CharField(max_length=100, blank=True)
    postcode = models.CharField(max_length=20, blank=True)

    phone = models.CharField(max_length=50, blank=True)
    email = models.EmailField(blank=True)

    prescribing_group = models.CharField(max_length=255, blank=True)
    is_active = models.BooleanField(default=True)

    source_dataset = models.ForeignKey(
        OdpDataset,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="contractors",
    )
    source_resource = models.ForeignKey(
        OdpResource,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="contractors",
    )
    latest_import_batch = models.ForeignKey(
        OdpContractorImportBatch,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="promoted_contractors",
    )

    raw_row = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ["name", "ods_code"]

    def __str__(self):
        return f"{self.ods_code} - {self.name}"


class OdpEpdFact(TimeStampedModel):
    snapshot_month = models.DateField()

    year_month = models.CharField(max_length=10, blank=True)
    icb_code = models.CharField(max_length=20, blank=True)
    postcode = models.CharField(max_length=20, blank=True)

    bnf_presentation_code = models.CharField(max_length=50, blank=True)
    bnf_presentation_name = models.CharField(max_length=500, blank=True)
    snomed_code = models.CharField(max_length=50, blank=True)

    items = models.DecimalField(max_digits=18, decimal_places=2, null=True, blank=True)
    quantity = models.DecimalField(max_digits=18, decimal_places=2, null=True, blank=True)
    total_quantity = models.DecimalField(max_digits=18, decimal_places=2, null=True, blank=True)
    nic = models.DecimalField(max_digits=18, decimal_places=2, null=True, blank=True)
    actual_cost = models.DecimalField(max_digits=18, decimal_places=2, null=True, blank=True)

    source_row_count = models.PositiveIntegerField(default=0)

    source_dataset = models.ForeignKey(
        OdpDataset,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="epd_facts",
    )
    source_resource = models.ForeignKey(
        OdpResource,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="epd_facts",
    )
    latest_import_batch = models.ForeignKey(
        OdpEpdAggregateImportBatch,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="promoted_facts",
    )

    class Meta:
        ordering = ["-snapshot_month", "postcode", "bnf_presentation_code"]
        constraints = [
            models.UniqueConstraint(
                fields=[
                    "snapshot_month",
                    "year_month",
                    "icb_code",
                    "postcode",
                    "bnf_presentation_code",
                    "snomed_code",
                ],
                name="nhs_odp_epd_fact_unique_key",
            )
        ]
        indexes = [
            models.Index(fields=["snapshot_month"]),
            models.Index(fields=["postcode"]),
            models.Index(fields=["icb_code"]),
            models.Index(fields=["bnf_presentation_code"]),
            models.Index(fields=["snomed_code"]),
        ]

    def __str__(self):
        return (
            f"{self.snapshot_month} | {self.postcode} | "
            f"{self.bnf_presentation_code} | {self.snomed_code}"
        )