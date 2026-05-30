"""
TechCart — SAS Token Service
------------------------------
Issues scoped, short-lived User Delegation SAS tokens backed by Azure AD
credentials instead of account storage keys.

Security model
--------------
BEFORE (vulnerable):
    token = generate_sas(
        account_name=...,
        account_key=STORAGE_ACCOUNT_KEY,   # full account key — massive blast radius
        container_name="assets",
        permission=ContainerSasPermissions(read=True, write=True, delete=True),
        expiry=datetime.utcnow() + timedelta(days=365),   # never expires in practice
    )

AFTER (this file):
  1. Credentials come from DefaultAzureCredential (Managed Identity / OIDC) —
     no account key in environment variables or code.
  2. Each token is scoped to a single blob path, not the whole container.
  3. Permissions are constructed per-action (read-only vs. write-only).
  4. Expiry defaults to 1 hour; hard maximum of 24 hours.
  5. User-delegation keys are cached and rotated automatically.
"""

import logging
from datetime import UTC, datetime, timedelta
from typing import Literal

from azure.identity import DefaultAzureCredential
from azure.storage.blob import (
    BlobClient,
    BlobSasPermissions,
    BlobServiceClient,
    UserDelegationKey,
    generate_blob_sas,
)

from config.storage_config import StorageConfig

logger = logging.getLogger(__name__)

SasScope = Literal["read", "write", "read_write"]


class SasTokenService:
    """Issues per-blob SAS tokens using user-delegation keys (no account key)."""

    # How far ahead of the token expiry we request a new delegation key.
    # Keeps us from issuing tokens that expire after the delegation key does.
    _KEY_BUFFER_MINUTES: int = 5

    def __init__(self, config: StorageConfig) -> None:
        self._config = config
        self._credential = DefaultAzureCredential()
        self._service_client = BlobServiceClient(
            account_url=config.account_url,
            credential=self._credential,
        )
        self._delegation_key: UserDelegationKey | None = None
        self._delegation_key_expiry: datetime | None = None

    # ── Public API ────────────────────────────────────────────────────────

    def get_read_url(self, container: str, blob_name: str, expiry_hours: int | None = None) -> str:
        """Return a pre-signed URL that allows reading a single blob."""
        return self._generate_url(container, blob_name, scope="read", expiry_hours=expiry_hours)

    def get_write_url(self, container: str, blob_name: str, expiry_hours: int | None = None) -> str:
        """Return a pre-signed URL that allows writing (create/overwrite) a single blob."""
        return self._generate_url(container, blob_name, scope="write", expiry_hours=expiry_hours)

    def get_read_write_url(
        self, container: str, blob_name: str, expiry_hours: int | None = None
    ) -> str:
        """Return a pre-signed URL with read + write on a single blob (use sparingly)."""
        return self._generate_url(
            container, blob_name, scope="read_write", expiry_hours=expiry_hours
        )

    # ── Internal helpers ──────────────────────────────────────────────────

    def _generate_url(
        self,
        container: str,
        blob_name: str,
        scope: SasScope,
        expiry_hours: int | None,
    ) -> str:
        hours = self._validated_expiry(expiry_hours)
        now = datetime.now(tz=UTC)
        expiry = now + timedelta(hours=hours)

        delegation_key = self._get_delegation_key(expiry)
        permissions = self._build_permissions(scope)

        sas_token = generate_blob_sas(
            account_name=self._config.account_name,
            container_name=container,
            blob_name=blob_name,
            user_delegation_key=delegation_key,
            permission=permissions,
            expiry=expiry,
            start=now - timedelta(minutes=2),  # small clock-skew buffer
        )

        blob_client: BlobClient = self._service_client.get_blob_client(
            container=container, blob=blob_name
        )
        url = f"{blob_client.url}?{sas_token}"
        logger.info(
            "Issued %s SAS token for %s/%s, expires %s",
            scope,
            container,
            blob_name,
            expiry.isoformat(),
        )
        return url

    def _get_delegation_key(self, token_expiry: datetime) -> UserDelegationKey:
        """Return a cached delegation key, fetching a new one when needed."""
        buffer = timedelta(minutes=self._KEY_BUFFER_MINUTES)
        if (
            self._delegation_key is None
            or self._delegation_key_expiry is None
            or token_expiry + buffer >= self._delegation_key_expiry
        ):
            key_expiry = token_expiry + timedelta(hours=1)
            self._delegation_key = self._service_client.get_user_delegation_key(
                key_start_time=datetime.now(tz=UTC),
                key_expiry_time=key_expiry,
            )
            self._delegation_key_expiry = key_expiry
            logger.debug("Fetched new user delegation key, valid until %s", key_expiry)
        return self._delegation_key

    def _validated_expiry(self, expiry_hours: int | None) -> int:
        hours = expiry_hours if expiry_hours is not None else self._config.sas_expiry_hours
        if hours < 1:
            raise ValueError("SAS token expiry must be at least 1 hour.")
        if hours > self._config.sas_max_expiry_hours:
            raise ValueError(
                f"SAS token expiry {hours}h exceeds maximum "
                f"{self._config.sas_max_expiry_hours}h."
            )
        return hours

    @staticmethod
    def _build_permissions(scope: SasScope) -> BlobSasPermissions:
        return {
            "read": BlobSasPermissions(read=True),
            "write": BlobSasPermissions(create=True, write=True),
            "read_write": BlobSasPermissions(read=True, create=True, write=True),
        }[scope]
