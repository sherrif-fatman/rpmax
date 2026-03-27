import logging
from datetime import datetime
from typing import Any, Dict, Optional

from django.utils.dateparse import parse_datetime

from nhs_odp.models import OdpDataset, OdpResource
from nhs_odp.services.client import NhsOdpClient


logger = logging.getLogger(__name__)


def _parse_dt(value: Optional[str]):
    if not value:
        return None

    parsed = parse_datetime(value)
    if parsed:
        return parsed

    # Fallback for odd timestamp formats if needed later
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except Exception:
        return None


def sync_dataset_metadata(client: Optional[NhsOdpClient] = None, dataset_name: Optional[str] = None) -> int:
    """
    Sync one dataset or all datasets from NHS ODP into local metadata tables.

    Returns number of datasets processed.
    """
    client = client or NhsOdpClient()

    if dataset_name:
        dataset_names = [dataset_name]
    else:
        dataset_names = client.package_list()

    processed = 0

    for name in dataset_names:
        package = client.package_show(name)
        _upsert_dataset(package)
        processed += 1

    return processed


def _upsert_dataset(package: Dict[str, Any]) -> OdpDataset:
    dataset, _ = OdpDataset.objects.update_or_create(
        ckan_id=package["id"],
        defaults={
            "name": package.get("name", ""),
            "title": package.get("title", package.get("name", "")),
            "notes": package.get("notes", "") or "",
            "state": package.get("state", "") or "",
            "version": package.get("version", "") or "",
            "author": package.get("author", "") or "",
            "maintainer": package.get("maintainer", "") or "",
            "license_title": package.get("license_title", "") or "",
            "license_id": package.get("license_id", "") or "",
            "owner_org": package.get("owner_org", "") or "",
            "source_url": package.get("url", "") or "",
            "metadata_modified": _parse_dt(package.get("metadata_modified")),
            "raw_metadata": package,
        },
    )

    resources = package.get("resources", [])
    seen_resource_ids = []

    for index, resource in enumerate(resources):
        resource_obj, _ = OdpResource.objects.update_or_create(
            ckan_id=resource["id"],
            defaults={
                "dataset": dataset,
                "name": resource.get("name", "") or "",
                "description": resource.get("description", "") or "",
                "format": resource.get("format", "") or "",
                "url": resource.get("url", "") or "",
                "datastore_active": bool(resource.get("datastore_active", False)),
                "resource_type": resource.get("resource_type", "") or "",
                "last_modified": _parse_dt(resource.get("last_modified")),
                "metadata_modified": _parse_dt(resource.get("metadata_modified")),
                "position": index,
                "raw_metadata": resource,
            },
        )
        seen_resource_ids.append(resource_obj.ckan_id)

    dataset.resources.exclude(ckan_id__in=seen_resource_ids).delete()

    return dataset