variable "name_prefix" {
  description = "Naming prefix (e.g. techcart-dev)."
  type        = string
}

variable "location" {
  description = "Azure region."
  type        = string
}

variable "resource_group_name" {
  description = "Resource group name."
  type        = string
}

variable "tenant_id" {
  description = "AAD tenant ID."
  type        = string
}

variable "sku" {
  description = "Key Vault SKU (standard or premium)."
  type        = string
  default     = "standard"
}

variable "soft_delete_retention_days" {
  description = "Soft-delete retention (7-90)."
  type        = number
  default     = 90

  validation {
    condition     = var.soft_delete_retention_days >= 7 && var.soft_delete_retention_days <= 90
    error_message = "soft_delete_retention_days must be between 7 and 90."
  }
}

variable "private_endpoint_subnet_id" {
  description = "Subnet ID for the KV private endpoint."
  type        = string
}

variable "kv_private_dns_zone_id" {
  description = "Private DNS zone ID for privatelink.vaultcore.azure.net."
  type        = string
}

variable "log_analytics_workspace_id" {
  description = "Workspace ID for diagnostic settings."
  type        = string
}

variable "admin_object_ids" {
  description = "Break-glass admin AAD object IDs (granted Key Vault Administrator)."
  type        = list(string)
  default     = []
}

variable "api_principal_id" {
  description = "Principal ID of the api-server identity (granted Secrets User)."
  type        = string
}

variable "worker_principal_id" {
  description = "Principal ID of the upload-worker identity (granted Secrets User)."
  type        = string
}

variable "tags" {
  description = "Tags."
  type        = map(string)
  default     = {}
}
