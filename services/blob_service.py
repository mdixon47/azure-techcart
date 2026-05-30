"""
TechCart — Blob Service
------------------------
All blob I/O goes through this service.  Clients never interact with the
Azure SDK directly — they get back pre-signed URLs or metadata only.

Key points:
  - BlobServiceClient is authenticated via DefaultAzureCredential (Managed
    Identity in production, CLI / environment credentials in dev).
  - No method returns raw connection strings or account keys.
  - Download URLs are short-lived SAS URLs, not direct blob URLs, so the
    blob endpoint never receives unauthenticated requests.
"""

import logging
import mimetypes
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import datetime

from azure.core.exceptions import ResourceNotFoundError
from azure.identity import DefaultAzureCredential
from azure.storage.blob import BlobProperties, BlobServiceClient, ContentSettings

from config.storage_config import StorageConfig
from services.sas_token_service import SasTokenService

logger = logging.getLogger(__name__)


@dataclass
class BlobMetadata:
    name: str
    container: str
    size: int
    content_type: str
    last_modified: datetime
    etag: str


class BlobService:
    """Read/write blobs; always authenticate with AAD credentials."""

    def __init__(self, config: StorageConfig, sas_service: SasTokenService) -> None:
        self._config = config
        self._sas = sas_service
        self._client = BlobServiceClient(
            account_url=config.account_url,
            credential=DefaultAzureCredential(),
        )

    # ── Read operations ───────────────────────────────────────────────────

    def get_download_url(self, container: str, blob_name: str, expiry_hours: int = 1) -> str:
        """Return a scoped read-only SAS URL for a single blob.

        The caller receives a URL valid for `expiry_hours` (default 1).
        After expiry the URL returns 403 — there is no persistent public URL.
        """
        self._assert_blob_exists(container, blob_name)
        return self._sas.get_read_url(container, blob_name, expiry_hours=expiry_hours)

    def get_metadata(self, container: str, blob_name: str) -> BlobMetadata:
        """Return metadata for a blob without issuing a download URL."""
        props: BlobProperties = (
            self._client.get_container_client(container)
            .get_blob_client(blob_name)
            .get_blob_properties()
        )
        return BlobMetadata(
            name=blob_name,
            container=container,
            size=props.size,
            content_type=props.content_settings.content_type or "application/octet-stream",
            last_modified=props.last_modified,
            etag=props.etag,
        )

    def list_blobs(self, container: str, prefix: str = "") -> Iterator[BlobMetadata]:
        """Yield metadata for all blobs under a prefix."""
        container_client = self._client.get_container_client(container)
        for blob in container_client.list_blobs(name_starts_with=prefix):
            yield BlobMetadata(
                name=blob.name,
                container=container,
                size=blob.size,
                content_type=blob.content_settings.content_type or "application/octet-stream",
                last_modified=blob.last_modified,
                etag=blob.etag,
            )

    # ── Write operations ──────────────────────────────────────────────────

    def get_upload_url(self, container: str, blob_name: str, expiry_hours: int = 1) -> str:
        """Return a write-only SAS URL. The caller can PUT to this URL once.

        The URL grants *create + write* permissions on the single named blob.
        It cannot be used to read, list, or delete any blob.
        """
        return self._sas.get_write_url(container, blob_name, expiry_hours=expiry_hours)

    def upload_bytes(
        self,
        container: str,
        blob_name: str,
        data: bytes,
        content_type: str | None = None,
    ) -> BlobMetadata:
        """Server-side upload (used by internal services, not end-users)."""
        inferred_type = content_type or _infer_content_type(blob_name)
        blob_client = self._client.get_container_client(container).get_blob_client(blob_name)
        blob_client.upload_blob(
            data,
            overwrite=True,
            content_settings=ContentSettings(content_type=inferred_type),
        )
        logger.info("Uploaded %s/%s (%d bytes)", container, blob_name, len(data))
        return self.get_metadata(container, blob_name)

    def delete_blob(self, container: str, blob_name: str) -> None:
        """Delete a single blob (requires Storage Blob Data Contributor or Owner)."""
        (self._client.get_container_client(container).get_blob_client(blob_name).delete_blob())
        logger.info("Deleted %s/%s", container, blob_name)

    # ── Private helpers ───────────────────────────────────────────────────

    def _assert_blob_exists(self, container: str, blob_name: str) -> None:
        try:
            self.get_metadata(container, blob_name)
        except ResourceNotFoundError as err:
            raise FileNotFoundError(f"Blob not found: {container}/{blob_name}") from err


def _infer_content_type(blob_name: str) -> str:
    mime, _ = mimetypes.guess_type(blob_name)
    return mime or "application/octet-stream"
