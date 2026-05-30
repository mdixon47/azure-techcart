output "api_principal_id" {
  description = "AAD principal (object) ID for the api-server identity."
  value       = azurerm_user_assigned_identity.api.principal_id
}

output "api_client_id" {
  description = "Client ID for the api-server identity."
  value       = azurerm_user_assigned_identity.api.client_id
}

output "api_identity_id" {
  description = "Resource ID for the api-server identity."
  value       = azurerm_user_assigned_identity.api.id
}

output "worker_principal_id" {
  description = "AAD principal ID for the upload-worker identity."
  value       = azurerm_user_assigned_identity.worker.principal_id
}

output "worker_client_id" {
  description = "Client ID for the upload-worker identity."
  value       = azurerm_user_assigned_identity.worker.client_id
}

output "worker_identity_id" {
  description = "Resource ID for the upload-worker identity."
  value       = azurerm_user_assigned_identity.worker.id
}

output "cdn_principal_id" {
  description = "AAD principal ID for the cdn-reader identity."
  value       = azurerm_user_assigned_identity.cdn.principal_id
}

output "cdn_client_id" {
  description = "Client ID for the cdn-reader identity."
  value       = azurerm_user_assigned_identity.cdn.client_id
}

output "cdn_identity_id" {
  description = "Resource ID for the cdn-reader identity."
  value       = azurerm_user_assigned_identity.cdn.id
}
