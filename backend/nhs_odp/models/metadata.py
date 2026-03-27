from django.db import models
from .base import TimeStampedModel


class OdpDataset(TimeStampedModel):
    """
    Stores high-level CKAN package metadata from NHS ODP.
    Example: a dataset such as contractor details or pharmacy dispensing data.
    """

    ckan_id = models.CharField(max_length=100, unique=True)
    name = models.CharField(max_length=255, unique=True)
    title = models.CharField(max_length=500)
    notes = models.TextField(blank=True)
    state = models.CharField(max_length=50, blank=True)
    version = models.CharField(max_length=100, blank=True)
    author = models.CharField(max_length=255, blank=True)
    maintainer = models.CharField(max_length=255, blank=True)
    license_title = models.CharField(max_length=255, blank=True)
    license_id = models.CharField(max_length=100, blank=True)
    owner_org = models.CharField(max_length=255, blank=True)
    source_url = models.URLField(blank=True)
    metadata_modified = models.DateTimeField(null=True, blank=True)
    raw_metadata = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ["title"]

    def __str__(self):
        return self.title


class OdpResource(TimeStampedModel):
    """
    Stores resource-level metadata belonging to an NHS ODP dataset.
    Example: a CSV, XLSX, API resource, or datastore-backed table.
    """

    dataset = models.ForeignKey(
        OdpDataset,
        on_delete=models.CASCADE,
        related_name="resources",
    )
    ckan_id = models.CharField(max_length=100, unique=True)
    name = models.CharField(max_length=500, blank=True)
    description = models.TextField(blank=True)
    format = models.CharField(max_length=50, blank=True)
    url = models.URLField(max_length=1000, blank=True)
    datastore_active = models.BooleanField(default=False)
    resource_type = models.CharField(max_length=100, blank=True)
    last_modified = models.DateTimeField(null=True, blank=True)
    metadata_modified = models.DateTimeField(null=True, blank=True)
    position = models.PositiveIntegerField(default=0)
    raw_metadata = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ["dataset__title", "position", "name"]

    def __str__(self):
        return f"{self.dataset.title} :: {self.name or self.ckan_id}"