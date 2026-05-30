# ─────────────────────────────────────────────────────────────────────────────
# Key Vault module — RBAC mode, private endpoint, diagnostics
#
# Hardening:
#   - rbac_authorization_enabled  = true   (no access policies)
#   - purge_protection_enabled    = true
#   - public_network_access_enabled = false
#   - soft_delete_retention 7-90 days
# ─────────────────────────────────────────────────────────────────────────────

resource "random_string" "suffix" {
  length  = 4
  upper   = false
  special = false
  numeric = true
}

resource "azurerm_key_vault" "this" {
  # KV names: 3-24 chars, alphanumeric + dashes, must start with a letter.
  name                = substr("${var.name_prefix}-kv-${random_string.suffix.result}", 0, 24)
  location            = var.location
  resource_group_name = var.resource_group_name
  tenant_id           = var.tenant_id
  sku_name            = var.sku

  enabled_for_deployment          = false
  enabled_for_disk_encryption     = false
  enabled_for_template_deployment = false

  rbac_authorization_enabled    = true
  purge_protection_enabled      = true
  soft_delete_retention_days    = var.soft_delete_retention_days
  public_network_access_enabled = false

  network_acls {
    default_action = "Deny"
    bypass         = "AzureServices"
  }

  tags = var.tags
}

# ── Role assignments ────────────────────────────────────────────────────────

resource "azurerm_role_assignment" "admin" {
  for_each             = toset(var.admin_object_ids)
  scope                = azurerm_key_vault.this.id
  role_definition_name = "Key Vault Administrator"
  principal_id         = each.value
}

resource "azurerm_role_assignment" "api_secrets_user" {
  scope                = azurerm_key_vault.this.id
  role_definition_name = "Key Vault Secrets User"
  principal_id         = var.api_principal_id
}

resource "azurerm_role_assignment" "worker_secrets_user" {
  scope                = azurerm_key_vault.this.id
  role_definition_name = "Key Vault Secrets User"
  principal_id         = var.worker_principal_id
}

# ── Private endpoint ────────────────────────────────────────────────────────

resource "azurerm_private_endpoint" "kv" {
  name                = "${var.name_prefix}-kv-pe"
  location            = var.location
  resource_group_name = var.resource_group_name
  subnet_id           = var.private_endpoint_subnet_id
  tags                = var.tags

  private_service_connection {
    name                           = "${var.name_prefix}-kv-psc"
    private_connection_resource_id = azurerm_key_vault.this.id
    subresource_names              = ["vault"]
    is_manual_connection           = false
  }

  private_dns_zone_group {
    name                 = "kv-dns"
    private_dns_zone_ids = [var.kv_private_dns_zone_id]
  }
}

# ── Diagnostics ─────────────────────────────────────────────────────────────

resource "azurerm_monitor_diagnostic_setting" "kv" {
  name                       = "to-law"
  target_resource_id         = azurerm_key_vault.this.id
  log_analytics_workspace_id = var.log_analytics_workspace_id

  enabled_log {
    category = "AuditEvent"
  }

  enabled_log {
    category = "AzurePolicyEvaluationDetails"
  }

  enabled_metric {
    category = "AllMetrics"
  }
}
