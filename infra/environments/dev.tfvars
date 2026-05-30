# ─────────────────────────────────────────────────────────────────────────────
# Dev environment overrides
#
#   terraform plan  -var-file=environments/dev.tfvars
#   terraform apply -var-file=environments/dev.tfvars
# ─────────────────────────────────────────────────────────────────────────────

environment = "dev"
location    = "eastus"
project     = "techcart"

vnet_address_space            = ["10.40.0.0/20"]
subnet_private_endpoints_cidr = "10.40.0.0/24"
subnet_app_cidr               = "10.40.1.0/24"

storage_account_tier               = "Standard"
storage_account_replication        = "LRS"
storage_blob_soft_delete_days      = 7
storage_container_soft_delete_days = 7

keyvault_sku              = "standard"
keyvault_soft_delete_days = 7

log_analytics_retention_days = 30
log_analytics_sku            = "PerGB2018"

# Populate with developer AAD object IDs for break-glass access in dev.
admin_object_ids = []

tags = {
  cost_center = "engineering"
  criticality = "low"
}
