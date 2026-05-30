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
      version = "~> 4.74"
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
  # Remote state backend — all values supplied at init time via -backend-config
  # flags in CI (terraform.yml secrets) or a local override file.
  #
  # Bootstrap steps (run ONCE per subscription, outside Terraform):
  #   az group create -n tc-tfstate-rg -l eastus
  #   az storage account create -n tctfstate<unique> -g tc-tfstate-rg \
  #       --sku Standard_LRS --kind StorageV2 \
  #       --allow-blob-public-access false --min-tls-version TLS1_2
  #   az storage container create -n tfstate --account-name tctfstate<unique>
  #
  # Then set the following GitHub secrets on the repository:
  #   TF_BACKEND_RESOURCE_GROUP   → tc-tfstate-rg
  #   TF_BACKEND_STORAGE_ACCOUNT  → tctfstate<unique>
  #   TF_BACKEND_CONTAINER        → tfstate
  # ───────────────────────────────────────────────────────────────────────────
  backend "azurerm" {
    use_azuread_auth = true
    # resource_group_name, storage_account_name, container_name, and key are
    # injected by terraform init -backend-config in CI (terraform.yml).
  }
}
