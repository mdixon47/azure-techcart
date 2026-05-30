# ─────────────────────────────────────────────────────────────────────────────
# Provider configuration
# ─────────────────────────────────────────────────────────────────────────────

provider "azurerm" {
  features {
    key_vault {
      # Soft-delete + purge protection are enforced on the vault itself;
      # these flags govern Terraform's behavior on destroy.
      purge_soft_delete_on_destroy          = false
      purge_soft_deleted_secrets_on_destroy = false
      recover_soft_deleted_key_vaults       = true
      recover_soft_deleted_secrets          = true
    }

    resource_group {
      # Prevent accidental delete-with-resources.
      prevent_deletion_if_contains_resources = true
    }

    storage {
      data_plane_available = false
    }
  }

  # Subscription is taken from ARM_SUBSCRIPTION_ID / az login context.
  use_oidc                        = var.use_oidc
  storage_use_azuread             = true
  resource_provider_registrations = "none"
}

provider "azuread" {
  use_oidc = var.use_oidc
}

provider "random" {}
