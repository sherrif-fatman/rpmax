import logging
from typing import Any, Dict, List, Optional

import requests
from django.conf import settings


logger = logging.getLogger(__name__)


class NhsOdpClientError(Exception):
    pass


class NhsOdpClient:
    """
    Minimal CKAN client for the NHSBSA Open Data Portal.
    """

    def __init__(self, base_url: Optional[str] = None, timeout: int = 30):
        self.base_url = (
            base_url
            or getattr(settings, "NHS_ODP_API_BASE_URL", "https://opendata.nhsbsa.net/api/3/action/")
        )
        self.timeout = timeout

    def _build_url(self, action: str) -> str:
        return f"{self.base_url.rstrip('/')}/{action}"

    def _get(self, action: str, params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        url = self._build_url(action)

        try:
            response = requests.get(url, params=params or {}, timeout=self.timeout)
            response.raise_for_status()
        except requests.RequestException as exc:
            logger.exception("NHS ODP GET request failed: %s", url)
            raise NhsOdpClientError(f"GET request failed for {url}: {exc}") from exc

        data = response.json()

        if not data.get("success", False):
            error = data.get("error", "Unknown CKAN error")
            raise NhsOdpClientError(f"CKAN action '{action}' failed: {error}")

        return data["result"]

    def package_list(self) -> List[str]:
        return self._get("package_list")

    def package_show(self, dataset_name: str) -> Dict[str, Any]:
        return self._get("package_show", params={"id": dataset_name})

    def package_search(self, query: Optional[str] = None, rows: int = 100, start: int = 0) -> Dict[str, Any]:
        params: Dict[str, Any] = {
            "rows": rows,
            "start": start,
        }
        if query:
            params["q"] = query
        return self._get("package_search", params=params)

    def datastore_search_sql(self, sql: str) -> Dict[str, Any]:
        return self._get("datastore_search_sql", params={"sql": sql})
    
    def datastore_search(self, resource_id: str, limit: int = 5, offset: int = 0) -> Dict[str, Any]:
        return self._get(
            "datastore_search",
            params={
                "resource_id": resource_id,
                "limit": limit,
                "offset": offset,
            },
        )