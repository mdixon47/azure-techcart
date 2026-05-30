# ─────────────────────────────────────────────────────────────────────────────
# Computed locals — naming conventions, tags
# ─────────────────────────────────────────────────────────────────────────────

locals {
  # Short region code used in resource names (storage accounts cap at 24 chars).
  region_short = {
    eastus        = "eus"
    eastus2       = "eus2"
    westus        = "wus"
    westus2       = "wus2"
    westus3       = "wus3"
    centralus     = "cus"
    westeurope    = "weu"
    northeurope   = "neu"
    uksouth       = "uks"
    southeastasia = "sea"
  }

  region_code = lookup(local.region_short, var.location, substr(replace(var.location, "/[^a-z0-9]/", ""), 0, 4))

  # Naming building blocks
  name_prefix    = "${var.project}-${var.environment}"
  name_prefix_sa = "${var.project}${var.environment}${local.region_code}" # storage: no dashes, lowercase

  # Common tags merged onto every resource via module inputs.
  common_tags = merge(
    {
      project     = var.project
      environment = var.environment
      managed_by  = "terraform"
      repo        = "github.com/mdixon47/techcart"
      owner       = "platform"
    },
    var.tags,
  )

  # Container layout — matches the README RBAC table.
  containers = {
    uploads = {
      description = "Client uploads land here first; worker validates + promotes."
    }
    assets = {
      description = "Published assets served via SAS URLs."
    }
  }
}
