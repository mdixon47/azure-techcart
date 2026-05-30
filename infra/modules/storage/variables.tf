variable "name_prefix" {
  description = "Naming prefix (no dashes; storage accounts are alphanumeric only)."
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

variable "account_tier" {
  description = "Storage account tier."
  type        = string
  default     = "Standard"
}

variable "account_replication" {
  description = "Storage replication type."
  type        = string
  default     = "LRS"
}

variable "blob_soft_delete_days" {
  description = "Soft-delete retention for blobs."
  type        = number
  default     = 30
}

variable "container_soft_delete_days" {
  description = "Soft-delete retention for containers."
  type        = number
  default     = 30
}

variable "containers" {
  description = "Map of logical name → { description } describing containers to create."
  type = map(object({
    description = string
  }))
}

variable "private_endpoint_subnet_id" {
  description = "Subnet ID for the blob private endpoint."
  type        = string
}

variable "blob_private_dns_zone_id" {
  description = "Private DNS zone ID for privatelink.blob.core.windows.net."
  type        = string
}

variable "log_analytics_workspace_id" {
  description = "Workspace ID for diagnostic settings."
  type        = string
}

variable "tags" {
  description = "Tags."
  type        = map(string)
  default     = {}
}
