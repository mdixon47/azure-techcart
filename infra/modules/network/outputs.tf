output "vnet_id" {
  description = "Virtual network resource ID."
  value       = azurerm_virtual_network.vnet.id
}

output "vnet_name" {
  description = "Virtual network name."
  value       = azurerm_virtual_network.vnet.name
}

output "private_endpoints_subnet_id" {
  description = "Subnet ID for private endpoints."
  value       = azurerm_subnet.private_endpoints.id
}

output "app_subnet_id" {
  description = "Subnet ID for application workloads."
  value       = azurerm_subnet.app.id
}

output "blob_private_dns_zone_id" {
  description = "Private DNS zone ID for privatelink.blob.core.windows.net."
  value       = azurerm_private_dns_zone.blob.id
}

output "kv_private_dns_zone_id" {
  description = "Private DNS zone ID for privatelink.vaultcore.azure.net."
  value       = azurerm_private_dns_zone.kv.id
}
