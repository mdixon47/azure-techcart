# ─────────────────────────────────────────────────────────────────────────────
# Storage module — account, containers, private endpoint, diagnostics
#
# Security posture (matches README invariants and Checkov gates):
#   - allow_nested_items_to_be_public = false   (no anonymous blobs)
#   - shared_access_key_enabled       = false   (AAD only — no account key)
#   - min_tls_version                 = TLS1_2
#   - https_traffic_only_enabled      = true
#   - public_network_access_enabled   = false   (private endpoint only)
#   - infrastructure_encryption_enabled = true
#   - default_action = Deny (network rules)
# ─────────────────────────────────────────────────────────────────────────────

resource "random_string" "suffix" {
  length  = 4
  upper   = false
  special = false
  numeric = true
}

resource "azurerm_storage_account" "this" {
  # checkov:skip=CKV_AZURE_206:Replication is set per-environment via tfvars (GZRS in prod, LRS in dev).
  # checkov:skip=CKV_AZURE_33:Queue logging is configured via azurerm_storage_account_queue_properties below.
  # checkov:skip=CKV2_AZURE_1:Customer Managed Keys require a dedicated Key Vault key and are out of scope for this project's risk profile.
  # checkov:skip=CKV2_AZURE_21:Blob read/write/delete logging is captured via Azure Monitor diagnostic settings on the blob service endpoint (azurerm_monitor_diagnostic_setting.blob). The classic Storage Analytics logging block was removed in azurerm 4.x.
  # Storage account names: lowercase, 3-24 chars, alphanumeric.
  name                = substr("${var.name_prefix}${random_string.suffix.result}", 0, 24)
  resource_group_name = var.resource_group_name
  location            = var.location

  account_tier             = var.account_tier
  account_replication_type = var.account_replication
  account_kind             = "StorageV2"
  access_tier              = "Hot"

  # ── Hardening ───────────────────────────────────────────────────────────
  allow_nested_items_to_be_public   = false
  shared_access_key_enabled         = false
  min_tls_version                   = "TLS1_2"
  https_traffic_only_enabled        = true
  public_network_access_enabled     = false
  infrastructure_encryption_enabled = true
  default_to_oauth_authentication   = true
  cross_tenant_replication_enabled  = false
  local_user_enabled                = false
  sftp_enabled                      = false

  blob_properties {
    versioning_enabled       = true
    change_feed_enabled      = true
    last_access_time_enabled = true

    delete_retention_policy {
      days = var.blob_soft_delete_days
    }

    container_delete_retention_policy {
      days = var.container_soft_delete_days
    }
  }

  network_rules {
    default_action = "Deny"
    bypass         = ["AzureServices", "Logging", "Metrics"]
    ip_rules       = []
  }

  identity {
    type = "SystemAssigned"
  }

  tags = var.tags
}

# Queue logging — required even when queues are unused (CKV_AZURE_33).
resource "azurerm_storage_account_queue_properties" "this" {
  storage_account_id = azurerm_storage_account.this.id

  logging {
    delete                = true
    read                  = true
    write                 = true
    version               = "1.0"
    retention_policy_days = 10
  }
}

# ── Containers ──────────────────────────────────────────────────────────────

resource "azurerm_storage_container" "this" {
  # checkov:skip=CKV2_AZURE_21:Blob read/write/delete logging is captured via Azure Monitor diagnostic settings (azurerm_monitor_diagnostic_setting.blob). Classic Storage Analytics logging was removed in azurerm 4.x.
  for_each              = var.containers
  name                  = each.key
  storage_account_id    = azurerm_storage_account.this.id
  container_access_type = "private"

  metadata = {
    description = each.value.description
  }
}

# ── Private endpoint (blob) ─────────────────────────────────────────────────

resource "azurerm_private_endpoint" "blob" {
  name                = "${var.name_prefix}-blob-pe"
  location            = var.location
  resource_group_name = var.resource_group_name
  subnet_id           = var.private_endpoint_subnet_id
  tags                = var.tags

  private_service_connection {
    name                           = "${var.name_prefix}-blob-psc"
    private_connection_resource_id = azurerm_storage_account.this.id
    subresource_names              = ["blob"]
    is_manual_connection           = false
  }

  private_dns_zone_group {
    name                 = "blob-dns"
    private_dns_zone_ids = [var.blob_private_dns_zone_id]
  }
}

# ── Diagnostics ─────────────────────────────────────────────────────────────

resource "azurerm_monitor_diagnostic_setting" "blob" {
  name                       = "to-law"
  target_resource_id         = "${azurerm_storage_account.this.id}/blobServices/default"
  log_analytics_workspace_id = var.log_analytics_workspace_id

  enabled_log {
    category = "StorageRead"
  }

  enabled_log {
    category = "StorageWrite"
  }

  enabled_log {
    category = "StorageDelete"
  }

  enabled_metric {
    category = "Transaction"
  }
}
