# ─────────────────────────────────────────────────────────────────────────────
# Monitoring module — Log Analytics workspace
# ─────────────────────────────────────────────────────────────────────────────

resource "azurerm_log_analytics_workspace" "this" {
  name                = "${var.name_prefix}-law"
  location            = var.location
  resource_group_name = var.resource_group_name
  sku                 = var.sku
  retention_in_days   = var.retention_days

  # Required by Checkov CKV_AZURE_169 — disable local auth, AAD only.
  local_authentication_enabled = false

  internet_ingestion_enabled = true
  internet_query_enabled     = true

  tags = var.tags
}
