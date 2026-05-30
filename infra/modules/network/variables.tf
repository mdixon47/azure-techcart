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

variable "vnet_address_space" {
  description = "VNet address space."
  type        = list(string)
}

variable "subnet_private_endpoints_cidr" {
  description = "CIDR for private-endpoints subnet."
  type        = string
}

variable "subnet_app_cidr" {
  description = "CIDR for app/integration subnet."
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
