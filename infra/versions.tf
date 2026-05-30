# ─────────────────────────────────────────────────────────────────────────────
# Terraform + provider version pins
#
# Pinning major versions guards against breaking changes from upstream
# providers between CI runs.  Bump intentionally via Dependabot or a PR.
# ─────────────────────────────────────────────────────────────────────────────

terraform {
  required_version = ">= 1.7.0, < 2.0.0"

  required_providers {
    azurerm = {
      source  = "hashicorp/azurerm"
      version = "~> 4.14"
    }

    azuread = {
      source  = "hashicorp/azuread"
      version = "~> 3.0"
    }

    random = {
      source  = "hashicorp/random"
      version = "~> 3.6"
    }
  }

  # ───────────────────────────────────────────────────────────────────────────
  # Remote state backend (commented out until bootstrap storage exists).
  #
  # Bootstrap steps (run ONCE per subscription, outside Terraform):
  #   az group create -n tc-tfstate-rg -l eastus
  #   az storage account create -n tctfstate<unique> -g tc-tfstate-rg \
  #       --sku Standard_LRS --kind StorageV2 \
  #       --allow-blob-public-access false --min-tls-version TLS1_2
  #   az storage container create -n tfstate --account-name tctfstate<unique>
  #
  # Then uncomment and fill in the storage_account_name below.
  # ───────────────────────────────────────────────────────────────────────────
  # backend "azurerm" {
  #   resource_group_name  = "tc-tfstate-rg"
  #   storage_account_name = "tctfstate<unique>"
  #   container_name       = "tfstate"
  #   key                  = "techcart.tfstate"
  #   use_azuread_auth     = true
  # }
}
