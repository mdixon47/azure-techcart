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

variable "sku" {
  description = "Log Analytics workspace SKU."
  type        = string
  default     = "PerGB2018"
}

variable "retention_days" {
  description = "Workspace data retention.  Checkov CKV_AZURE_38 requires >=365."
  type        = number
  default     = 365

  validation {
    condition     = var.retention_days >= 30 && var.retention_days <= 730
    error_message = "retention_days must be between 30 and 730."
  }
}

variable "tags" {
  description = "Tags."
  type        = map(string)
  default     = {}
}
