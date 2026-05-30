"""
TechCart — Disable Anonymous Access Migration Script
------------------------------------------------------
Run ONCE against the production storage account to:
  1. Set allowBlobPublicAccess = false at the account level.
  2. Remove PublicAccess.CONTAINER / PublicAccess.BLOB from every container.
  3. Disable shared-key authentication (allowSharedKeyAccess = false).
  4. Apply default-deny network rules and restrict to known IP ranges / VNets.

Usage
-----
    export AZURE_SUBSCRIPTION_ID=<sub-id>
    export AZURE_RESOURCE_GROUP=<rg>
    export AZURE_STORAGE_ACCOUNT_NAME=<account>
    export STORAGE_ALLOWED_IPS=10.0.0.0/24,203.0.113.10
    export STORAGE_ALLOWED_VNETS=/subscriptions/.../subnets/api-subnet
    python scripts/disable_anonymous_access.py [--dry-run]

The script is idempotent — safe to re-run.
"""

import argparse
import logging
import os
import sys

from azure.identity import DefaultAzureCredential
from azure.mgmt.storage import StorageManagementClient
from azure.mgmt.storage.models import (
    IPRule,
    NetworkRuleSet,
    StorageAccountUpdateParameters,
    VirtualNetworkRule,
)
from azure.storage.blob import BlobServiceClient, PublicAccess

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-8s  %(message)s",
)
logger = logging.getLogger(__name__)


def main(dry_run: bool = False) -> int:
    subscription_id = _require_env("AZURE_SUBSCRIPTION_ID")
    resource_group = _require_env("AZURE_RESOURCE_GROUP")
    account_name = _require_env("AZURE_STORAGE_ACCOUNT_NAME")

    allowed_ips = _parse_csv(os.getenv("STORAGE_ALLOWED_IPS", ""))
    allowed_vnets = _parse_csv(os.getenv("STORAGE_ALLOWED_VNETS", ""))
    account_url = f"https://{account_name}.blob.core.windows.net"

    cred = DefaultAzureCredential()
    mgmt_client = StorageManagementClient(cred, subscription_id)
    blob_client = BlobServiceClient(account_url=account_url, credential=cred)

    action = "[DRY-RUN] Would apply" if dry_run else "Applying"

    # ── 1. Account-level: disable public blob access + shared key ─────────
    logger.info("%s account-level security hardening to '%s'…", action, account_name)
    if not dry_run:
        mgmt_client.storage_accounts.update(
            resource_group_name=resource_group,
            account_name=account_name,
            parameters=StorageAccountUpdateParameters(
                allow_blob_public_access=False,  # disables anonymous reads globally
                allow_shared_key_access=False,  # forces AAD / SAS via delegation key
            ),
        )
        logger.info("  ✓ allowBlobPublicAccess = false")
        logger.info("  ✓ allowSharedKeyAccess  = false")
    else:
        logger.info("  ~ allowBlobPublicAccess → false")
        logger.info("  ~ allowSharedKeyAccess  → false")

    # ── 2. Network rules: default-deny + allowlist ────────────────────────
    logger.info("%s network rules (default=Deny)…", action)
    ip_rules = [IPRule(ip_address_or_range=ip, action="Allow") for ip in allowed_ips]
    vnet_rules = [
        VirtualNetworkRule(virtual_network_resource_id=v, action="Allow") for v in allowed_vnets
    ]
    if not dry_run:
        mgmt_client.storage_accounts.update(
            resource_group_name=resource_group,
            account_name=account_name,
            parameters=StorageAccountUpdateParameters(
                network_rule_set=NetworkRuleSet(
                    default_action="Deny",
                    ip_rules=ip_rules,
                    virtual_network_rules=vnet_rules,
                )
            ),
        )
        logger.info(
            "  ✓ default_action = Deny  |  IPs: %s  |  VNets: %s", len(ip_rules), len(vnet_rules)
        )
    else:
        logger.info(
            "  ~ default_action → Deny  |  IPs: %d  |  VNets: %d", len(ip_rules), len(vnet_rules)
        )

    # ── 3. Container-level: strip any remaining public access settings ─────
    logger.info("%s container public access settings…", action)
    containers = list(blob_client.list_containers(include_metadata=True))
    if not containers:
        logger.warning("  No containers found in account '%s'.", account_name)
    for c in containers:
        container_name = c["name"]
        public_access = c.get("properties", {}).get("public_access")
        if public_access in (PublicAccess.CONTAINER, PublicAccess.BLOB, "container", "blob"):
            logger.info(
                "  Removing public access from container '%s' (was: %s)…",
                container_name,
                public_access,
            )
            if not dry_run:
                container_client = blob_client.get_container_client(container_name)
                container_client.set_container_access_policy(
                    signed_identifiers={}, public_access=None
                )
                logger.info("    ✓ Container '%s' → private", container_name)
        else:
            logger.info("  Container '%s' already private — no change needed.", container_name)

    logger.info("Migration complete%s.", " (dry-run — no changes written)" if dry_run else "")
    return 0


# ── Helpers ───────────────────────────────────────────────────────────────────


def _require_env(name: str) -> str:
    value = os.getenv(name)
    if not value:
        logger.error("Required environment variable '%s' is not set.", name)
        sys.exit(1)
    return value


def _parse_csv(value: str) -> list[str]:
    return [v.strip() for v in value.split(",") if v.strip()]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Disable anonymous blob access in TechCart storage."
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Log what would change without writing anything.",
    )
    args = parser.parse_args()
    sys.exit(main(dry_run=args.dry_run))
