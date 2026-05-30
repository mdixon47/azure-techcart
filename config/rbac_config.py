"""
TechCart — RBAC Configuration
-------------------------------
Maps application roles to the minimal Azure built-in role IDs required.

Role strategy (principle of least privilege):
  ┌─────────────────────────────┬─────────────────────────────────────────┐
  │ Application role            │ Azure built-in role                     │
  ├─────────────────────────────┼─────────────────────────────────────────┤
  │ asset_reader                │ Storage Blob Data Reader                │
  │ asset_uploader              │ Storage Blob Data Contributor (scoped)  │
  │ asset_manager               │ Storage Blob Data Owner                 │
  │ sas_issuer                  │ Storage Blob Delegator                  │
  └─────────────────────────────┴─────────────────────────────────────────┘

Previously the service principal had "Storage Account Contributor" (management
plane) which inadvertently allowed key rotation and full blob access.  These
IDs reflect data-plane-only roles assigned at container scope, not account
scope — so a compromised reader token cannot touch the uploads container.
"""

from dataclasses import dataclass

# Azure built-in role definition IDs (stable GUIDs — do not change)
ROLE_STORAGE_BLOB_DATA_READER = "2a2b9908-6ea1-4ae2-8e65-a410df84e7d1"
ROLE_STORAGE_BLOB_DATA_CONTRIBUTOR = "ba92f5b4-2d11-453d-a403-e96b0029c9fe"
ROLE_STORAGE_BLOB_DATA_OWNER = "b7e6dc6d-f1e8-4753-8033-0f276bb0955b"
ROLE_STORAGE_BLOB_DELEGATOR = "db58b8e5-c6ad-4a2a-8342-4190687cbf4a"


@dataclass(frozen=True)
class ContainerRoleBinding:
    """Binds a principal (service principal / managed identity) to a role
    scoped to a specific container."""

    principal_id: str
    container_name: str
    role_definition_id: str
    description: str = ""


# ── Upload-only service principal bindings ────────────────────────────────────
# The TechCart upload worker gets Contributor on the uploads container ONLY.
# It cannot read from assets/ or write to any other container.
UPLOAD_WORKER_BINDINGS: list[ContainerRoleBinding] = [
    ContainerRoleBinding(
        principal_id="${UPLOAD_WORKER_PRINCIPAL_ID}",
        container_name="uploads",
        role_definition_id=ROLE_STORAGE_BLOB_DATA_CONTRIBUTOR,
        description="Upload worker — write access to uploads container only",
    ),
]

# ── CDN / asset-serving service bindings ─────────────────────────────────────
# The CDN origin pull identity gets Reader on assets/ only.
CDN_READER_BINDINGS: list[ContainerRoleBinding] = [
    ContainerRoleBinding(
        principal_id="${CDN_PRINCIPAL_ID}",
        container_name="assets",
        role_definition_id=ROLE_STORAGE_BLOB_DATA_READER,
        description="CDN origin pull — read-only on assets container",
    ),
]

# ── SAS issuer (API server identity) ─────────────────────────────────────────
# The API server can issue user-delegation SAS tokens but cannot read/write
# blobs directly.  This is the minimum needed for SasTokenService.
SAS_ISSUER_BINDINGS: list[ContainerRoleBinding] = [
    ContainerRoleBinding(
        principal_id="${API_SERVER_PRINCIPAL_ID}",
        container_name="*",  # Delegator role is account-scoped; marker only
        role_definition_id=ROLE_STORAGE_BLOB_DELEGATOR,
        description="API server — issue user-delegation SAS tokens",
    ),
]
