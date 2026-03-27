#file download helper function

import logging
from pathlib import Path
from urllib.parse import urlparse

import requests

from nhs_odp.services.client import NhsOdpClientError


logger = logging.getLogger(__name__)


def download_file(url: str, destination_dir: str = "/tmp/nhs_odp") -> Path:
    """
    Download a file and return the local path.
    """
    Path(destination_dir).mkdir(parents=True, exist_ok=True)

    parsed = urlparse(url)
    filename = Path(parsed.path).name or "downloaded_file"
    filepath = Path(destination_dir) / filename

    try:
        with requests.get(url, stream=True, timeout=60) as response:
            response.raise_for_status()
            with open(filepath, "wb") as handle:
                for chunk in response.iter_content(chunk_size=8192):
                    if chunk:
                        handle.write(chunk)
    except requests.RequestException as exc:
        logger.exception("Failed to download file from %s", url)
        raise NhsOdpClientError(f"Failed to download file: {url}: {exc}") from exc

    return filepath