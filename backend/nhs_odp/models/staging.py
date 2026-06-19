from django.db import models

from .base import TimeStampedModel
from .metadata import OdpDataset, OdpResource


class OdpContractorImportBatch(TimeStampedModel):
    STATUS_PENDING = "pending"
    STATUS_STAGED = "staged"
    STATUS_PROMOTED = "promoted"
    STATUS_FAILED = "failed"

    STATUS_CHOICES = [
        (STATUS_PENDING, "Pending"),
        (STATUS_STAGED, "Staged"),
        (STATUS_PROMOTED, "Promoted"),
        (STATUS_FAILED, "Failed"),
    ]

    dataset = models.ForeignKey(
        OdpDataset,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="contractor_import_batches",
    )
    resource = models.ForeignKey(
        OdpResource,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="contractor_import_batches",
    )

    batch_label = models.CharField(max_length=255, blank=True)
    snapshot_month = models.DateField(null=True, blank=True)
    source_filename = models.CharField(max_length=500, blank=True)
    source_url = models.URLField(max_length=1000, blank=True)

    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default=STATUS_PENDING)

    total_rows = models.PositiveIntegerField(default=0)
    staged_rows = models.PositiveIntegerField(default=0)
    valid_rows = models.PositiveIntegerField(default=0)
    invalid_rows = models.PositiveIntegerField(default=0)
    promoted_rows = models.PositiveIntegerField(default=0)
    created_rows = models.PositiveIntegerField(default=0)
    updated_rows = models.PositiveIntegerField(default=0)
    skipped_rows = models.PositiveIntegerField(default=0)

    started_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    notes = models.TextField(blank=True)
    raw_metadata = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.batch_label or f"Contractor batch {self.pk}"


class OdpContractorStagingRow(TimeStampedModel):
    STATUS_PENDING = "pending"
    STATUS_VALID = "valid"
    STATUS_INVALID = "invalid"
    STATUS_PROMOTED = "promoted"
    STATUS_SKIPPED = "skipped"

    STATUS_CHOICES = [
        (STATUS_PENDING, "Pending"),
        (STATUS_VALID, "Valid"),
        (STATUS_INVALID, "Invalid"),
        (STATUS_PROMOTED, "Promoted"),
        (STATUS_SKIPPED, "Skipped"),
    ]

    import_batch = models.ForeignKey(
        OdpContractorImportBatch,
        on_delete=models.CASCADE,
        related_name="staging_rows",
    )

    row_number = models.PositiveIntegerField()

    ods_code = models.CharField(max_length=50, blank=True)
    name = models.CharField(max_length=255, blank=True)
    contractor_type_name = models.CharField(max_length=100, blank=True)
    status_text = models.CharField(max_length=100, blank=True)

    address_line_1 = models.CharField(max_length=255, blank=True)
    address_line_2 = models.CharField(max_length=255, blank=True)
    address_line_3 = models.CharField(max_length=255, blank=True)
    city = models.CharField(max_length=100, blank=True)
    county = models.CharField(max_length=100, blank=True)
    postcode = models.CharField(max_length=20, blank=True)

    phone = models.CharField(max_length=50, blank=True)
    email = models.EmailField(blank=True)

    region_name = models.CharField(max_length=255, blank=True)
    icb_name = models.CharField(max_length=255, blank=True)
    prescribing_group = models.CharField(max_length=255, blank=True)

    is_active = models.BooleanField(default=True)

    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default=STATUS_PENDING)
    validation_errors = models.JSONField(default=list, blank=True)
    promoted_at = models.DateTimeField(null=True, blank=True)

    raw_row = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ["import_batch_id", "row_number"]
        unique_together = [("import_batch", "row_number")]

    def __str__(self):
        return f"Batch {self.import_batch_id} row {self.row_number}"


class OdpEpdImportBatch(TimeStampedModel):
    STATUS_PENDING = "pending"
    STATUS_STAGED = "staged"
    STATUS_FAILED = "failed"

    STATUS_CHOICES = [
        (STATUS_PENDING, "Pending"),
        (STATUS_STAGED, "Staged"),
        (STATUS_FAILED, "Failed"),
    ]

    dataset = models.ForeignKey(
        OdpDataset,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="epd_import_batches",
    )
    resource = models.ForeignKey(
        OdpResource,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="epd_import_batches",
    )

    batch_label = models.CharField(max_length=255, blank=True)
    snapshot_month = models.DateField(null=True, blank=True)
    source_filename = models.CharField(max_length=500, blank=True)
    source_url = models.URLField(max_length=1000, blank=True)

    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default=STATUS_PENDING)

    total_rows = models.PositiveIntegerField(default=0)
    staged_rows = models.PositiveIntegerField(default=0)
    valid_rows = models.PositiveIntegerField(default=0)
    invalid_rows = models.PositiveIntegerField(default=0)

    started_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    notes = models.TextField(blank=True)
    raw_metadata = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.batch_label or f"EPD batch {self.pk}"


class OdpEpdStagingRow(TimeStampedModel):
    STATUS_PENDING = "pending"
    STATUS_VALID = "valid"
    STATUS_INVALID = "invalid"

    STATUS_CHOICES = [
        (STATUS_PENDING, "Pending"),
        (STATUS_VALID, "Valid"),
        (STATUS_INVALID, "Invalid"),
    ]

    import_batch = models.ForeignKey(
        OdpEpdImportBatch,
        on_delete=models.CASCADE,
        related_name="staging_rows",
    )

    row_number = models.PositiveIntegerField()

    year_month = models.CharField(max_length=10, blank=True)

    regional_office_code = models.CharField(max_length=20, blank=True)
    icb_code = models.CharField(max_length=20, blank=True)
    pco_code = models.CharField(max_length=20, blank=True)
    practice_code = models.CharField(max_length=20, blank=True)
    postcode = models.CharField(max_length=20, blank=True)

    bnf_presentation_code = models.CharField(max_length=50, blank=True)
    bnf_presentation_name = models.CharField(max_length=500, blank=True)
    snomed_code = models.CharField(max_length=50, blank=True)

    quantity = models.DecimalField(max_digits=18, decimal_places=2, null=True, blank=True)
    items = models.DecimalField(max_digits=18, decimal_places=2, null=True, blank=True)
    total_quantity = models.DecimalField(max_digits=18, decimal_places=2, null=True, blank=True)
    nic = models.DecimalField(max_digits=18, decimal_places=2, null=True, blank=True)
    actual_cost = models.DecimalField(max_digits=18, decimal_places=2, null=True, blank=True)

    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default=STATUS_PENDING)
    validation_errors = models.JSONField(default=list, blank=True)
    raw_row = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ["import_batch_id", "row_number"]
        unique_together = [("import_batch", "row_number")]

    def __str__(self):
        return f"EPD batch {self.import_batch_id} row {self.row_number}"
    
#aggregate staging models due to size of data set

class OdpEpdAggregateImportBatch(TimeStampedModel):
        STATUS_PENDING = "pending"
        STATUS_STAGED = "staged"
        STATUS_FAILED = "failed"

        STATUS_CHOICES = [
            (STATUS_PENDING, "Pending"),
            (STATUS_STAGED, "Staged"),
            (STATUS_FAILED, "Failed"),
        ]

        dataset = models.ForeignKey(
            OdpDataset,
            on_delete=models.SET_NULL,
            null=True,
            blank=True,
            related_name="epd_aggregate_import_batches",
        )
        resource = models.ForeignKey(
            OdpResource,
            on_delete=models.SET_NULL,
            null=True,
            blank=True,
            related_name="epd_aggregate_import_batches",
        )

        batch_label = models.CharField(max_length=255, blank=True)
        snapshot_month = models.DateField(null=True, blank=True)

        source_filename = models.CharField(max_length=500, blank=True)
        source_url = models.URLField(max_length=1000, blank=True)

        status = models.CharField(max_length=20, choices=STATUS_CHOICES, default=STATUS_PENDING)

        total_source_rows = models.PositiveIntegerField(default=0)
        aggregated_rows = models.PositiveIntegerField(default=0)

        started_at = models.DateTimeField(null=True, blank=True)
        completed_at = models.DateTimeField(null=True, blank=True)

        notes = models.TextField(blank=True)
        raw_metadata = models.JSONField(default=dict, blank=True)

        class Meta:
            ordering = ["-created_at"]
            verbose_name = "ODP EPD aggregate import batch"
            verbose_name_plural = "ODP EPD aggregate import batches"

        def __str__(self):
            return self.batch_label or f"EPD aggregate batch {self.pk}"


class OdpEpdAggregateStagingRow(TimeStampedModel):
    import_batch = models.ForeignKey(
        OdpEpdAggregateImportBatch,
        on_delete=models.CASCADE,
        related_name="staging_rows",
    )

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

    class Meta:
        ordering = ["import_batch_id", "postcode", "bnf_presentation_code"]
        constraints = [
            models.UniqueConstraint(
                fields=[
                    "import_batch",
                    "year_month",
                    "icb_code",
                    "postcode",
                    "bnf_presentation_code",
                    "snomed_code",
                ],
                name="nhs_odp_epd_agg_stage_unique_key",
            )
        ]

    def __str__(self):
        return (
            f"{self.year_month} | {self.postcode} | "
            f"{self.bnf_presentation_code} | {self.snomed_code}"
        )
    


# tracks batches that are being imported for Snomed and VPPID etc

class BnfSnomedMappingImportBatch(TimeStampedModel):
    source_filename = models.CharField(max_length=255, blank=True)
    source_month = models.DateField(null=True, blank=True)
    imported_rows = models.PositiveIntegerField(default=0)
    promoted_rows = models.PositiveIntegerField(default=0)
    status = models.CharField(max_length=32, default="pending")
    notes = models.TextField(blank=True)

    def __str__(self):
        return f"{self.id} | {self.source_filename} | {self.status}"
    

# Staging table for pre-promotion checking to the main table

class BnfSnomedMappingStagingRow(TimeStampedModel):
    import_batch = models.ForeignKey(
        BnfSnomedMappingImportBatch,
        on_delete=models.CASCADE,
        related_name="staging_rows",
    )

    bnf_code = models.CharField(max_length=50, blank=True)
    snomed_code = models.CharField(max_length=50, blank=True)

    product_level = models.CharField(max_length=32, blank=True)
    vmp_id = models.CharField(max_length=64, blank=True)
    amp_id = models.CharField(max_length=64, blank=True)
    vmpp_id = models.CharField(max_length=64, blank=True)
    ampp_id = models.CharField(max_length=64, blank=True)

    bnf_description = models.TextField(blank=True)
    source_row_number = models.PositiveIntegerField(default=0)
    dmd_entity_type = models.CharField(max_length=16, blank=True)

    class Meta:
        indexes = [
            models.Index(fields=["bnf_code"]),
            models.Index(fields=["snomed_code"]),
            models.Index(fields=["vmpp_id"]),
            models.Index(fields=["ampp_id"]),
        ]