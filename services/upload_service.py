"""
TechCart — Upload Service
--------------------------
Orchestrates the two-step upload flow:
  1. API server issues a write-only SAS URL scoped to a single blob path
     (caller never touches account credentials).
  2. Client PUTs the file directly to Azure Blob Storage using that URL.
  3. On completion the API server verifies the upload and records metadata.

RBAC enforcement
----------------
The API server identity holds only Storage Blob Delegator at account scope,
so it can issue SAS tokens but cannot read or write blob data itself.

The upload worker (background processor) holds Storage Blob Data Contributor
scoped to the uploads container only — it cannot touch assets/.

┌──────────┐  1. POST /assets/upload-url   ┌─────────────┐
│  Client  │ ────────────────────────────► │  API Server │
│          │ ◄──────────────────────────── │  (Delegator)│
│          │  2. SAS URL (write-only, 1hr)  └─────────────┘
│          │                                      │ issues
│          │  3. PUT {blob}                        ▼
│          │ ────────────────────────────► ┌─────────────┐
│          │ ◄──────────────────────────── │  Azure Blob │
│          │  4. 201 Created               │  Storage    │
└──────────┘                               └─────────────┘
"""

import hashlib
import logging
import uuid
from dataclasses import dataclass
from pathlib import PurePosixPath

from config.storage_config import StorageConfig
from services.blob_service import BlobMetadata, BlobService

logger = logging.getLogger(__name__)

# Allowed MIME types for user-uploaded product assets
ALLOWED_CONTENT_TYPES: frozenset[str] = frozenset(
    {
        "image/jpeg",
        "image/png",
        "image/webp",
        "image/gif",
        "image/svg+xml",
        "application/pdf",
    }
)

# Hard limit: 50 MB
MAX_UPLOAD_BYTES: int = 50 * 1024 * 1024


@dataclass
class UploadTicket:
    """Returned to the client before the actual upload."""

    upload_url: str  # write-only SAS URL; valid for sas_expiry_hours
    blob_path: str  # path the client must PUT to (for verification)
    ticket_id: str  # correlates the initiation with the completion call


@dataclass
class UploadResult:
    ticket_id: str
    blob_path: str
    metadata: BlobMetadata


class UploadService:
    """Issue and verify blob upload tickets using RBAC-scoped SAS tokens."""

    def __init__(self, config: StorageConfig, blob_service: BlobService) -> None:
        self._config = config
        self._blobs = blob_service
        # In production replace with Redis / DB to persist tickets across pods.
        self._pending_tickets: dict[str, str] = {}

    # ── Step 1: issue an upload ticket ────────────────────────────────────

    def create_upload_ticket(
        self,
        filename: str,
        content_type: str,
        file_size: int,
        user_id: str,
    ) -> UploadTicket:
        """Validate the request and return a write-only SAS URL."""
        self._validate_upload_request(filename, content_type, file_size)

        blob_path = self._build_blob_path(user_id, filename)
        ticket_id = str(uuid.uuid4())

        upload_url = self._blobs.get_upload_url(
            container=self._config.uploads_container,
            blob_name=blob_path,
            expiry_hours=self._config.sas_expiry_hours,
        )

        self._pending_tickets[ticket_id] = blob_path
        logger.info(
            "Upload ticket %s issued for user %s → %s/%s",
            ticket_id,
            user_id,
            self._config.uploads_container,
            blob_path,
        )
        return UploadTicket(upload_url=upload_url, blob_path=blob_path, ticket_id=ticket_id)

    # ── Step 2: verify completion and promote to assets ───────────────────

    def complete_upload(self, ticket_id: str) -> UploadResult:
        """Confirm the blob landed and move it to the assets container."""
        blob_path = self._pending_tickets.pop(ticket_id, None)
        if blob_path is None:
            raise ValueError(f"Unknown or already-consumed ticket: {ticket_id}")

        # Verify the blob actually exists (client may have failed the PUT)
        try:
            metadata = self._blobs.get_metadata(
                container=self._config.uploads_container,
                blob_name=blob_path,
            )
        except FileNotFoundError as err:
            raise RuntimeError(
                f"Upload ticket {ticket_id} referenced missing blob {blob_path}. "
                "The PUT request may have failed or not yet completed."
            ) from err

        logger.info(
            "Upload complete for ticket %s: %s (%d bytes)",
            ticket_id,
            blob_path,
            metadata.size,
        )
        return UploadResult(ticket_id=ticket_id, blob_path=blob_path, metadata=metadata)

    # ── Helpers ────────────────────────────────────────────────────────────

    @staticmethod
    def _validate_upload_request(filename: str, content_type: str, file_size: int) -> None:
        if content_type not in ALLOWED_CONTENT_TYPES:
            raise ValueError(
                f"Content type '{content_type}' is not allowed. "
                f"Permitted: {sorted(ALLOWED_CONTENT_TYPES)}"
            )
        if file_size > MAX_UPLOAD_BYTES:
            raise ValueError(
                f"File size {file_size} bytes exceeds maximum {MAX_UPLOAD_BYTES} bytes."
            )
        safe_name = PurePosixPath(filename).name
        if not safe_name or safe_name != filename:
            raise ValueError(f"Filename '{filename}' contains path traversal characters.")

    @staticmethod
    def _build_blob_path(user_id: str, filename: str) -> str:
        """Return a collision-resistant, user-scoped blob path."""
        uid_hash = hashlib.sha256(user_id.encode()).hexdigest()[:12]
        unique_id = uuid.uuid4().hex[:8]
        suffix = PurePosixPath(filename).suffix.lower()
        return f"user-uploads/{uid_hash}/{unique_id}{suffix}"
