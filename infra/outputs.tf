# ─────────────────────────────────────────────────────────────────────────────
# Root outputs — surface values needed for app config / CI
# ─────────────────────────────────────────────────────────────────────────────

output "resource_group_name" {
  description = "Resource group hosting all TechCart infra."
  value       = azurerm_resource_group.rg.name
}

output "storage_account_name" {
  description = "Storage account name (used as STORAGE_ACCOUNT_NAME env var)."
  value       = module.storage.storage_account_name
}

output "storage_account_primary_blob_endpoint" {
  description = "Primary blob endpoint URL."
  value       = module.storage.primary_blob_endpoint
}

output "container_names" {
  description = "Map of logical name → container name."
  value       = module.storage.container_names
}

output "api_identity_client_id" {
  description = "Client ID of the api-server managed identity."
  value       = module.identity.api_client_id
}

output "worker_identity_client_id" {
  description = "Client ID of the upload-worker managed identity."
  value       = module.identity.worker_client_id
}

output "cdn_identity_client_id" {
  description = "Client ID of the cdn-reader managed identity."
  value       = module.identity.cdn_client_id
}

output "key_vault_name" {
  description = "Key Vault name."
  value       = module.keyvault.vault_name
}

output "key_vault_uri" {
  description = "Key Vault DNS URI (used as KEY_VAULT_URI env var)."
  value       = module.keyvault.vault_uri
}

output "log_analytics_workspace_id" {
  description = "Log Analytics workspace resource ID."
  value       = module.monitoring.workspace_id
}

output "vnet_id" {
  description = "Virtual network resource ID."
  value       = module.network.vnet_id
}
