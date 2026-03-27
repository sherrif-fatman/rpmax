import logging
from typing import Any, Dict, List, Optional

from nhs_odp.models import OdpResource
from nhs_odp.services.client import NhsOdpClient


logger = logging.getLogger(__name__)


def quote_identifier(identifier: str) -> str:
    """
    Safely quote a CKAN datastore resource identifier for SQL.
    """
    escaped = identifier.replace('"', '""')
    return f'"{escaped}"'


def fetch_datastore_sample(resource: OdpResource, limit: int = 5) -> Dict[str, Any]:
    """
    Fetch a small sample of rows from a datastore-backed CKAN resource.
    """
    if not resource.ckan_id:
        raise ValueError("Resource has no CKAN ID")

    client = NhsOdpClient()
    table = quote_identifier(resource.ckan_id)
    sql = f"SELECT * FROM {table} LIMIT {int(limit)}"

    return client.datastore_search_sql(sql)


def fetch_epd_aggregated_sample(
    resource: OdpResource,
    limit: int = 100,
) -> Dict[str, Any]:
    """
    Run a grouped aggregate query against an EPD datastore resource.
    """
    if not resource.ckan_id:
        raise ValueError("Resource has no CKAN ID")

    client = NhsOdpClient()
    table = quote_identifier(resource.ckan_id)

    sql = f"""
        SELECT
            "YEAR_MONTH",
            "ICB_CODE",
            "PCO_CODE",
            "POSTCODE",
            "BNF_PRESENTATION_CODE",
            "SNOMED_CODE",
            SUM(CAST("ITEMS" AS numeric)) AS items,
            SUM(CAST("QUANTITY" AS numeric)) AS quantity,
            SUM(CAST("TOTAL_QUANTITY" AS numeric)) AS total_quantity,
            SUM(CAST("NIC" AS numeric)) AS nic,
            SUM(CAST("ACTUAL_COST" AS numeric)) AS actual_cost,
            COUNT(*) AS source_row_count
        FROM {table}
        GROUP BY
            "YEAR_MONTH",
            "ICB_CODE",
            "PCO_CODE",
            "POSTCODE",
            "BNF_PRESENTATION_CODE",
            "SNOMED_CODE"
        LIMIT {int(limit)}
    """

    return client.datastore_search_sql(sql)


def fetch_epd_distinct_year_months(resource: OdpResource) -> Dict[str, Any]:
    """
    Check what YEAR_MONTH values exist in the datastore.
    """
    if not resource.ckan_id:
        raise ValueError("Resource has no CKAN ID")

    client = NhsOdpClient()
    table = quote_identifier(resource.ckan_id)

    sql = f"""
        SELECT DISTINCT "YEAR_MONTH"
        FROM {table}
        ORDER BY "YEAR_MONTH" DESC
    """

    return client.datastore_search_sql(sql)


def fetch_datastore_search_sample(resource: OdpResource, limit: int = 5) -> Dict[str, Any]:
    if not resource.ckan_id:
        raise ValueError("Resource has no CKAN ID")

    client = NhsOdpClient()
    return client.datastore_search(resource_id=resource.ckan_id, limit=limit)