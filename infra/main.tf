# ─────────────────────────────────────────────────────────────────────────────
# Root composition — wires modules together
# ─────────────────────────────────────────────────────────────────────────────

data "azurerm_client_config" "current" {}

# ── Resource group ──────────────────────────────────────────────────────────

resource "azurerm_resource_group" "rg" {
  name     = "${local.name_prefix}-rg"
  location = var.location
  tags     = local.common_tags
}

# ── Monitoring (created first so other modules can stream diagnostics) ──────

module "monitoring" {
  source = "./modules/monitoring"

  name_prefix         = local.name_prefix
  location            = azurerm_resource_group.rg.location
  resource_group_name = azurerm_resource_group.rg.name
  retention_days      = var.log_analytics_retention_days
  sku                 = var.log_analytics_sku
  tags                = local.common_tags
}

# ── Network (VNet + private DNS zones + private-endpoints subnet) ───────────

module "network" {
  source = "./modules/network"

  name_prefix                   = local.name_prefix
  location                      = azurerm_resource_group.rg.location
  resource_group_name           = azurerm_resource_group.rg.name
  vnet_address_space            = var.vnet_address_space
  subnet_private_endpoints_cidr = var.subnet_private_endpoints_cidr
  subnet_app_cidr               = var.subnet_app_cidr
  log_analytics_workspace_id    = module.monitoring.workspace_id
  tags                          = local.common_tags
}

# ── Identities ──────────────────────────────────────────────────────────────

module "identity" {
  source = "./modules/identity"

  name_prefix         = local.name_prefix
  location            = azurerm_resource_group.rg.location
  resource_group_name = azurerm_resource_group.rg.name
  tags                = local.common_tags
}

# ── Storage account + containers + private endpoint ─────────────────────────

module "storage" {
  source = "./modules/storage"

  name_prefix                = local.name_prefix_sa
  location                   = azurerm_resource_group.rg.location
  resource_group_name        = azurerm_resource_group.rg.name
  account_tier               = var.storage_account_tier
  account_replication        = var.storage_account_replication
  blob_soft_delete_days      = var.storage_blob_soft_delete_days
  container_soft_delete_days = var.storage_container_soft_delete_days
  containers                 = local.containers
  private_endpoint_subnet_id = module.network.private_endpoints_subnet_id
  blob_private_dns_zone_id   = module.network.blob_private_dns_zone_id
  log_analytics_workspace_id = module.monitoring.workspace_id
  tags                       = local.common_tags
}

# ── RBAC (role assignments) ─────────────────────────────────────────────────

module "rbac" {
  source = "./modules/rbac"

  storage_account_id   = module.storage.storage_account_id
  uploads_container_id = module.storage.container_ids["uploads"]
  assets_container_id  = module.storage.container_ids["assets"]

  api_principal_id    = module.identity.api_principal_id
  worker_principal_id = module.identity.worker_principal_id
  cdn_principal_id    = module.identity.cdn_principal_id

  admin_object_ids = var.admin_object_ids
}

# ── Key Vault + secrets + private endpoint ──────────────────────────────────

module "keyvault" {
  source = "./modules/keyvault"

  name_prefix                = local.name_prefix
  location                   = azurerm_resource_group.rg.location
  resource_group_name        = azurerm_resource_group.rg.name
  tenant_id                  = data.azurerm_client_config.current.tenant_id
  sku                        = var.keyvault_sku
  soft_delete_retention_days = var.keyvault_soft_delete_days
  private_endpoint_subnet_id = module.network.private_endpoints_subnet_id
  kv_private_dns_zone_id     = module.network.kv_private_dns_zone_id
  log_analytics_workspace_id = module.monitoring.workspace_id
  admin_object_ids           = var.admin_object_ids
  api_principal_id           = module.identity.api_principal_id
  worker_principal_id        = module.identity.worker_principal_id
  tags                       = local.common_tags
}
