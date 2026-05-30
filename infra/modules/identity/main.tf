# ─────────────────────────────────────────────────────────────────────────────
# Identity module — user-assigned managed identities
#
# Three least-privilege identities matching README's RBAC table:
#   - api-server     → issues SAS (Storage Blob Delegator)
#   - upload-worker  → reads/writes uploads container only
#   - cdn-reader     → reads assets container only
# ─────────────────────────────────────────────────────────────────────────────

resource "azurerm_user_assigned_identity" "api" {
  name                = "${var.name_prefix}-api-id"
  location            = var.location
  resource_group_name = var.resource_group_name
  tags                = var.tags
}

resource "azurerm_user_assigned_identity" "worker" {
  name                = "${var.name_prefix}-worker-id"
  location            = var.location
  resource_group_name = var.resource_group_name
  tags                = var.tags
}

resource "azurerm_user_assigned_identity" "cdn" {
  name                = "${var.name_prefix}-cdn-id"
  location            = var.location
  resource_group_name = var.resource_group_name
  tags                = var.tags
}
