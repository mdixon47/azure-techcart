# ─────────────────────────────────────────────────────────────────────────────
# Root input variables
# ─────────────────────────────────────────────────────────────────────────────

variable "environment" {
  description = "Deployment environment (dev, stage, prod).  Drives naming + sizing."
  type        = string

  validation {
    condition     = contains(["dev", "stage", "prod"], var.environment)
    error_message = "environment must be one of: dev, stage, prod."
  }
}

variable "location" {
  description = "Azure region for all resources."
  type        = string
  default     = "eastus"
}

variable "project" {
  description = "Short project identifier used in resource names (lowercase, <=8 chars)."
  type        = string
  default     = "techcart"

  validation {
    condition     = can(regex("^[a-z][a-z0-9]{1,7}$", var.project))
    error_message = "project must be 2-8 lowercase alphanumerics, starting with a letter."
  }
}

variable "tags" {
  description = "Tags applied to every resource.  Merged with computed tags in locals.tf."
  type        = map(string)
  default     = {}
}

variable "use_oidc" {
  description = "Use OIDC federation (GitHub Actions → Azure) for provider auth."
  type        = bool
  default     = false
}

# ── Networking ──────────────────────────────────────────────────────────────

variable "vnet_address_space" {
  description = "CIDR block for the project VNet."
  type        = list(string)
  default     = ["10.40.0.0/20"]
}

variable "subnet_private_endpoints_cidr" {
  description = "CIDR for the private-endpoints subnet."
  type        = string
  default     = "10.40.0.0/24"
}

variable "subnet_app_cidr" {
  description = "CIDR for the application/integration subnet (reserved for App Service / Container Apps)."
  type        = string
  default     = "10.40.1.0/24"
}

# ── Storage ─────────────────────────────────────────────────────────────────

variable "storage_account_tier" {
  description = "Storage account tier (Standard or Premium)."
  type        = string
  default     = "Standard"
}

variable "storage_account_replication" {
  description = "Storage replication (LRS, ZRS, GRS, GZRS).  Use GZRS for prod."
  type        = string
  default     = "LRS"
}

variable "storage_blob_soft_delete_days" {
  description = "Retention for soft-deleted blobs."
  type        = number
  default     = 30
}

variable "storage_container_soft_delete_days" {
  description = "Retention for soft-deleted containers."
  type        = number
  default     = 30
}

# ── Key Vault ───────────────────────────────────────────────────────────────

variable "keyvault_sku" {
  description = "Key Vault SKU (standard or premium)."
  type        = string
  default     = "standard"
}

variable "keyvault_soft_delete_days" {
  description = "Key Vault soft-delete retention (7-90)."
  type        = number
  default     = 90
}

# ── Monitoring ──────────────────────────────────────────────────────────────

variable "log_analytics_retention_days" {
  description = "Log Analytics workspace retention.  Checkov requires >=365."
  type        = number
  default     = 365
}

variable "log_analytics_sku" {
  description = "Log Analytics workspace SKU."
  type        = string
  default     = "PerGB2018"
}

# ── Identity ────────────────────────────────────────────────────────────────

variable "admin_object_ids" {
  description = "AAD object IDs granted Key Vault Administrator + Storage Blob Data Owner (break-glass)."
  type        = list(string)
  default     = []
}
