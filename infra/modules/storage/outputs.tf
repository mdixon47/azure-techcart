output "storage_account_id" {
  description = "Storage account resource ID."
  value       = azurerm_storage_account.this.id
}

output "storage_account_name" {
  description = "Storage account name."
  value       = azurerm_storage_account.this.name
}

output "primary_blob_endpoint" {
  description = "Primary blob service endpoint."
  value       = azurerm_storage_account.this.primary_blob_endpoint
}

output "container_ids" {
  description = "Map of logical name → container resource ID."
  value       = { for k, c in azurerm_storage_container.this : k => c.resource_manager_id }
}

output "container_names" {
  description = "Map of logical name → container name."
  value       = { for k, c in azurerm_storage_container.this : k => c.name }
}

output "private_endpoint_id" {
  description = "Blob private endpoint resource ID."
  value       = azurerm_private_endpoint.blob.id
}
