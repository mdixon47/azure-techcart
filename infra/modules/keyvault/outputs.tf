output "vault_id" {
  description = "Key Vault resource ID."
  value       = azurerm_key_vault.this.id
}

output "vault_name" {
  description = "Key Vault name."
  value       = azurerm_key_vault.this.name
}

output "vault_uri" {
  description = "Key Vault DNS URI."
  value       = azurerm_key_vault.this.vault_uri
}

output "private_endpoint_id" {
  description = "Key Vault private endpoint resource ID."
  value       = azurerm_private_endpoint.kv.id
}
