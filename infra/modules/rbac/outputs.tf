output "api_role_assignment_id" {
  description = "Role assignment ID for the api-server Delegator role."
  value       = azurerm_role_assignment.api_delegator.id
}

output "worker_role_assignment_id" {
  description = "Role assignment ID for the upload-worker Contributor role."
  value       = azurerm_role_assignment.worker_uploads.id
}

output "cdn_role_assignment_id" {
  description = "Role assignment ID for the cdn-reader Reader role."
  value       = azurerm_role_assignment.cdn_assets.id
}
