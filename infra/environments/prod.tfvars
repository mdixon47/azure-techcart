# ─────────────────────────────────────────────────────────────────────────────
# Production environment overrides
#
#   terraform plan  -var-file=environments/prod.tfvars
#   terraform apply -var-file=environments/prod.tfvars
# ─────────────────────────────────────────────────────────────────────────────

environment = "prod"
location    = "eastus"
project     = "techcart"

vnet_address_space            = ["10.50.0.0/20"]
subnet_private_endpoints_cidr = "10.50.0.0/24"
subnet_app_cidr               = "10.50.1.0/24"

storage_account_tier               = "Standard"
storage_account_replication        = "GZRS"
storage_blob_soft_delete_days      = 30
storage_container_soft_delete_days = 30

keyvault_sku              = "standard"
keyvault_soft_delete_days = 90

log_analytics_retention_days = 365
log_analytics_sku            = "PerGB2018"

# IMPORTANT: Populate with the AAD object IDs of authorized break-glass operators
# before applying prod.  Leaving empty means only the deploying SP/user has access.
admin_object_ids = []

tags = {
  cost_center = "platform"
  criticality = "high"
  compliance  = "required"
}
