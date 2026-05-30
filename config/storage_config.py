"""
TechCart — Storage Configuration
---------------------------------
Defines the Azure Blob Storage settings that enforce the post-fix security
posture:
  - Anonymous (public) container access:  DISABLED
  - Default action:                        Deny
  - Shared-key access:                     Disabled (SAS tokens via AAD only)
  - Allowed IP ranges:                     Explicitly listed (no wildcard)

Previously, containers were created with PublicAccess.CONTAINER, allowing
unauthenticated reads of every asset blob — the root cause of the scraping
incident.  These defaults prevent that from ever being the case again.
"""

import os
from dataclasses import dataclass, field


@dataclass(frozen=True)
class StorageConfig:
    # ── Connection identity ────────────────────────────────────────────────
    account_name: str
    account_url: str

    # ── Container defaults ─────────────────────────────────────────────────
    # FIXED: was PublicAccess.CONTAINER — now None (no anonymous read)
    default_public_access: str | None = None  # None → private

    # Prevents SAS tokens signed with the account key; forces Azure AD / RBAC
    allow_shared_key_access: bool = False

    # ── Network rules ──────────────────────────────────────────────────────
    default_action: str = "Deny"  # block all traffic not in allowlist
    allowed_ip_ranges: list[str] = field(default_factory=list)
    allowed_virtual_network_ids: list[str] = field(default_factory=list)

    # ── SAS token defaults (used by SasTokenService) ───────────────────────
    sas_expiry_hours: int = 1  # short-lived; prevents replay attacks
    sas_max_expiry_hours: int = 24  # hard ceiling; never issue > 24-hour SAS

    # ── Container names ────────────────────────────────────────────────────
    assets_container: str = "assets"
    uploads_container: str = "uploads"

    @classmethod
    def from_env(cls) -> "StorageConfig":
        account_name = os.environ["AZURE_STORAGE_ACCOUNT_NAME"]
        return cls(
            account_name=account_name,
            account_url=f"https://{account_name}.blob.core.windows.net",
            sas_expiry_hours=int(os.getenv("SAS_EXPIRY_HOURS", "1")),
            allowed_ip_ranges=_parse_csv(os.getenv("STORAGE_ALLOWED_IPS", "")),
            allowed_virtual_network_ids=_parse_csv(os.getenv("STORAGE_ALLOWED_VNETS", "")),
        )


def _parse_csv(value: str) -> list[str]:
    return [v.strip() for v in value.split(",") if v.strip()]
