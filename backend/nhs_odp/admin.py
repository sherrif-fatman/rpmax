from django.contrib import admin

from nhs_odp.models import (
    OdpContractor,
    OdpContractorImportBatch,
    OdpContractorStagingRow,
    OdpContractorType,
    OdpDataset,
    OdpEpdAggregateImportBatch,
    OdpEpdAggregateStagingRow,
    OdpEpdImportBatch,
    OdpEpdStagingRow,
    OdpIntegratedCareBoard,
    OdpRegion,
    OdpResource,
    OdpEpdFact,
)


class OdpResourceInline(admin.TabularInline):
    model = OdpResource
    extra = 0
    fields = (
        "name",
        "format",
        "datastore_active",
        "resource_type",
        "position",
    )
    readonly_fields = fields
    show_change_link = True


@admin.register(OdpDataset)
class OdpDatasetAdmin(admin.ModelAdmin):
    list_display = ("title", "name", "state", "metadata_modified", "updated_at")
    search_fields = ("title", "name", "notes")
    readonly_fields = ("created_at", "updated_at", "metadata_modified", "raw_metadata")
    inlines = [OdpResourceInline]


@admin.register(OdpResource)
class OdpResourceAdmin(admin.ModelAdmin):
    list_display = ("name", "dataset", "format", "datastore_active", "resource_type", "last_modified")
    search_fields = ("name", "dataset__title", "dataset__name")
    list_filter = ("format", "datastore_active", "resource_type")
    readonly_fields = ("created_at", "updated_at", "last_modified", "metadata_modified", "raw_metadata")


@admin.register(OdpContractorType)
class OdpContractorTypeAdmin(admin.ModelAdmin):
    search_fields = ("name",)
    list_display = ("name", "updated_at")


@admin.register(OdpRegion)
class OdpRegionAdmin(admin.ModelAdmin):
    search_fields = ("name",)
    list_display = ("name", "updated_at")


@admin.register(OdpIntegratedCareBoard)
class OdpIntegratedCareBoardAdmin(admin.ModelAdmin):
    search_fields = ("name",)
    list_display = ("name", "updated_at")


@admin.register(OdpContractorImportBatch)
class OdpContractorImportBatchAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "batch_label",
        "status",
        "total_rows",
        "valid_rows",
        "invalid_rows",
        "promoted_rows",
        "created_at",
    )
    list_filter = ("status", "dataset", "resource")
    search_fields = ("batch_label", "source_filename", "source_url")
    readonly_fields = (
        "created_at",
        "updated_at",
        "started_at",
        "completed_at",
        "raw_metadata",
    )


@admin.register(OdpContractor)
class OdpContractorAdmin(admin.ModelAdmin):
    list_display = (
        "ods_code",
        "name",
        "contractor_type",
        "postcode",
        "is_active",
        "updated_at",
    )
    search_fields = ("ods_code", "name", "postcode", "city")
    list_filter = ("contractor_type", "is_active", "region", "icb")
    readonly_fields = ("created_at", "updated_at", "raw_row")


@admin.register(OdpEpdImportBatch)
class OdpEpdImportBatchAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "batch_label",
        "snapshot_month",
        "status",
        "total_rows",
        "valid_rows",
        "invalid_rows",
        "created_at",
    )
    list_filter = ("status", "dataset", "resource", "snapshot_month")
    search_fields = ("batch_label", "source_filename", "source_url")
    readonly_fields = (
        "created_at",
        "updated_at",
        "started_at",
        "completed_at",
        "raw_metadata",
    )


@admin.register(OdpEpdStagingRow)
class OdpEpdStagingRowAdmin(admin.ModelAdmin):
    list_display = (
        "import_batch",
        "row_number",
        "year_month",
        "practice_code",
        "postcode",
        "bnf_presentation_code",
        "items",
        "actual_cost",
        "status",
    )
    list_filter = ("status", "year_month", "regional_office_code", "icb_code", "pco_code")
    search_fields = ("practice_code", "postcode", "bnf_presentation_code", "snomed_code")
    readonly_fields = ("created_at", "updated_at", "raw_row", "validation_errors")


@admin.register(OdpEpdAggregateImportBatch)
class OdpEpdAggregateImportBatchAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "batch_label",
        "snapshot_month",
        "status",
        "total_source_rows",
        "aggregated_rows",
        "created_at",
    )
    list_filter = ("status", "dataset", "resource", "snapshot_month")
    search_fields = ("batch_label", "source_filename", "source_url")
    readonly_fields = (
        "created_at",
        "updated_at",
        "started_at",
        "completed_at",
        "raw_metadata",
    )


@admin.register(OdpEpdAggregateStagingRow)
class OdpEpdAggregateStagingRowAdmin(admin.ModelAdmin):
    list_display = (
        "import_batch",
        "year_month",
        "postcode",
        "icb_code",
        "bnf_presentation_code",
        "items",
        "actual_cost",
        "source_row_count",
    )
    list_filter = ("year_month", "icb_code")
    search_fields = ("postcode", "bnf_presentation_code", "snomed_code")
    readonly_fields = ("created_at", "updated_at")

@admin.register(OdpEpdFact)
class OdpEpdFactAdmin(admin.ModelAdmin):
    list_display = (
        "snapshot_month",
        "postcode",
        "icb_code",
        "bnf_presentation_code",
        "snomed_code",
        "items",
        "actual_cost",
        "source_row_count",
    )
    list_filter = ("snapshot_month", "icb_code")
    search_fields = ("postcode", "bnf_presentation_code", "snomed_code")
    readonly_fields = ("created_at", "updated_at")