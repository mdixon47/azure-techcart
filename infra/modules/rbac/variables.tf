variable "storage_account_id" {
  description = "Storage account resource ID (scope for account-wide roles)."
  type        = string
}

variable "uploads_container_id" {
  description = "Resource manager ID of the uploads container."
  type        = string
}

variable "assets_container_id" {
  description = "Resource manager ID of the assets container."
  type        = string
}

variable "api_principal_id" {
  description = "Principal ID of the api-server identity."
  type        = string
}

variable "worker_principal_id" {
  description = "Principal ID of the upload-worker identity."
  type        = string
}

variable "cdn_principal_id" {
  description = "Principal ID of the cdn-reader identity."
  type        = string
}

variable "admin_object_ids" {
  description = "Break-glass admin AAD object IDs."
  type        = list(string)
  default     = []
}
