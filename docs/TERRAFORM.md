# Terraform Infrastructure

This document is the reference for the Azure infrastructure that backs the
TechCart API. The source lives under [`infra/`](../infra) and follows a
modular layout so that storage, identity, networking, RBAC, secrets, and
observability evolve independently.

---

## Table of contents

- [Layout](#layout)
- [Architecture](#architecture)
- [Modules](#modules)
- [Root inputs](#root-inputs)
- [Root outputs](#root-outputs)
- [Environments](#environments)
- [Security posture](#security-posture)
- [Validation and scanning](#validation-and-scanning)
- [Operational runbook](#operational-runbook)
- [Remote state bootstrap](#remote-state-bootstrap)
- [Conventions](#conventions)

---

## Layout

```
infra/
├── versions.tf             # Terraform + provider version pins
├── providers.tf            # azurerm / azuread / random provider config
├── variables.tf            # Root input variables (with validation)
├── locals.tf               # Naming conventions, region codes, common tags
├── main.tf                 # Wires modules together
├── outputs.tf              # Surface values for app config / CI
├── .gitignore              # Excludes state, plans, lockfiles
├── environments/
│   ├── dev.tfvars          # Dev overrides — cheap, short retention
│   └── prod.tfvars         # Prod overrides — durable, long retention
└── modules/
    ├── monitoring/         # Log Analytics workspace
    ├── network/            # VNet, subnets, NSG, private DNS zones
    ├── identity/           # 3 user-assigned managed identities
    ├── storage/            # Storage account, containers, blob PE, queue logs
    ├── rbac/               # Role assignments (least privilege)
    └── keyvault/           # Key Vault, role assignments, KV PE
```

---

## Architecture

```
                            ┌──────────────────────────────────────┐
                            │           Resource Group             │
                            │           techcart-{env}-rg          │
                            └──────────────────────────────────────┘
                                            │
        ┌───────────────────┬───────────────┼────────────────┬──────────────────┐
        ▼                   ▼               ▼                ▼                  ▼
  ┌───────────┐       ┌───────────┐   ┌───────────┐    ┌───────────┐      ┌───────────┐
  │   VNet    │       │  Storage  │   │ Key Vault │    │ Identity  │      │ Log Anal. │
  │  + DNS    │◄──────┤  Account  │   │           │    │  (3 MIs)  │      │ Workspace │
  │   zones   │   PE  │           │   │           │    │           │      │           │
  └───────────┘       └───────────┘   └───────────┘    └───────────┘      └───────────┘
        ▲                   ▲               ▲                │                  ▲
        │                   │ RBAC          │ RBAC           │                  │
        │                   ├───────────────┼────────────────┘                  │
        │                   │               │                                   │
        │   ┌───────────────┴───┐   ┌───────┴─────────┐                         │
        │   │ Storage Blob      │   │ Key Vault       │                         │
        │   │ Delegator (api)   │   │ Secrets User    │                         │
        │   │ Data Contributor  │   │ (api + worker)  │                         │
        │   │ (worker → uploads)│   └─────────────────┘                         │
        │   │ Data Reader       │                                               │
        │   │ (cdn → assets)    │                                               │
        │   └───────────────────┘                                               │
        │                                                                       │
        └────── diagnostic settings (storage / KV / NSG) ───────────────────────┘
```

Every data-plane resource (storage, Key Vault) is reached **only** through a
private endpoint inside the project VNet. Public network access is denied at
the resource level; AAD is the only authentication mechanism.

---

## Modules

### `monitoring`

Provisions a Log Analytics workspace with AAD-only auth and the retention
configured per environment. Every other module sends its diagnostic stream
here.

| Input | Type | Default | Notes |
|---|---|---|---|
| `name_prefix` | string | — | e.g. `techcart-dev` |
| `location` | string | — | Azure region |
| `resource_group_name` | string | — | |
| `sku` | string | `PerGB2018` | |
| `retention_days` | number | `365` | 30–730. Checkov CKV_AZURE_38 requires ≥365 for prod. |

**Outputs:** `workspace_id`, `workspace_customer_id`, `workspace_name`.

### `network`

Creates the VNet, two subnets (`snet-private-endpoints`, `snet-app`), an NSG
on the private-endpoints subnet, and two private DNS zones
(`privatelink.blob.core.windows.net`, `privatelink.vaultcore.azure.net`)
linked to the VNet.

| Input | Type | Notes |
|---|---|---|
| `vnet_address_space` | list(string) | Default `["10.40.0.0/20"]` (dev) / `["10.50.0.0/20"]` (prod) |
| `subnet_private_endpoints_cidr` | string | `/24` carved out of the VNet |
| `subnet_app_cidr` | string | Delegated to `Microsoft.Web/serverFarms` for future App Service / Container Apps |
| `log_analytics_workspace_id` | string | Diagnostics target |

**Outputs:** `vnet_id`, `private_endpoints_subnet_id`, `app_subnet_id`,
`blob_private_dns_zone_id`, `kv_private_dns_zone_id`.

### `identity`

Three user-assigned managed identities — one per workload role from the
application's [RBAC table](../README.md#rbac--principle-of-least-privilege):

| Identity | Purpose |
|---|---|
| `${prefix}-api-id` | Flask API server — issues user-delegation SAS |
| `${prefix}-worker-id` | Upload worker — validates and promotes blobs |
| `${prefix}-cdn-id` | CDN/edge reader for published assets |

**Outputs:** `*_principal_id`, `*_client_id`, `*_identity_id` for each of
api / worker / cdn.

### `storage`

The hardened storage account, the `uploads` and `assets` containers, the
blob private endpoint, queue-service logging, and blob diagnostic settings.

Security flags enforced on the account:

```hcl
allow_nested_items_to_be_public   = false
shared_access_key_enabled         = false
min_tls_version                   = "TLS1_2"
https_traffic_only_enabled        = true
public_network_access_enabled     = false
infrastructure_encryption_enabled = true
default_to_oauth_authentication   = true
cross_tenant_replication_enabled  = false
local_user_enabled                = false
sftp_enabled                      = false
network_rules.default_action      = "Deny"
```

Blob properties: versioning on, change feed on, last-access tracking on,
soft-delete configurable per environment.

**Inputs of note:** `containers` (map of name → `{ description }`),
`account_replication` (`LRS`/`ZRS`/`GRS`/`GZRS`).

**Outputs:** `storage_account_id`, `storage_account_name`,
`primary_blob_endpoint`, `container_ids`, `container_names`,
`private_endpoint_id`.

### `rbac`

Wires the managed identities to the storage account at the **minimum** scope
required, plus optional break-glass admin access.

| Principal | Role | Scope |
|---|---|---|
| `api-server` | Storage Blob Delegator | storage account |
| `upload-worker` | Storage Blob Data Contributor | `uploads/` container |
| `cdn-reader` | Storage Blob Data Reader | `assets/` container |
| `admin_object_ids[*]` | Storage Blob Data Owner | storage account |

The api-server identity can **issue** SAS tokens but cannot read or write
blob data itself — preventing the API from becoming a privileged data path.

### `keyvault`

RBAC-mode Key Vault, purge protection always on, public network access
denied, private endpoint into the project VNet. Role assignments mirror the
storage layout:

| Principal | Role |
|---|---|
| `admin_object_ids[*]` | Key Vault Administrator |
| `api-server` | Key Vault Secrets User |
| `upload-worker` | Key Vault Secrets User |

**Inputs:** `sku` (`standard`/`premium`), `soft_delete_retention_days`
(7–90, validated), tenant ID, subnet/DNS IDs.

**Outputs:** `vault_id`, `vault_name`, `vault_uri`, `private_endpoint_id`.

---

## Root inputs

The full list lives in [`infra/variables.tf`](../infra/variables.tf); the
ones most often overridden:

| Variable | Default | Description |
|---|---|---|
| `environment` | — | `dev`, `stage`, or `prod` (validated) |
| `location` | `eastus` | Azure region |
| `project` | `techcart` | 2–8 lowercase alphanumerics (validated) |
| `vnet_address_space` | `["10.40.0.0/20"]` | VNet CIDR |
| `storage_account_replication` | `LRS` | Use `GZRS` for prod |
| `storage_blob_soft_delete_days` | `30` | |
| `keyvault_soft_delete_days` | `90` | 7–90 (validated) |
| `log_analytics_retention_days` | `365` | 30–730 (validated) |
| `admin_object_ids` | `[]` | AAD object IDs for break-glass access |
| `use_oidc` | `false` | Set `true` when authenticating via GitHub OIDC |
| `tags` | `{}` | Merged onto every resource alongside computed tags |

---

## Root outputs

These outputs are intended to feed the application's environment variables
or CI secrets directly:

| Output | Maps to env var | Purpose |
|---|---|---|
| `storage_account_name` | `STORAGE_ACCOUNT_NAME` | App configuration |
| `storage_account_primary_blob_endpoint` | `STORAGE_ACCOUNT_URL` | App configuration |
| `container_names` | — | Logical-name → container-name map |
| `api_identity_client_id` | `AZURE_CLIENT_ID` (API workload) | Workload identity |
| `worker_identity_client_id` | `AZURE_CLIENT_ID` (worker) | Workload identity |
| `cdn_identity_client_id` | `AZURE_CLIENT_ID` (CDN) | Workload identity |
| `key_vault_name` | — | Operational reference |
| `key_vault_uri` | `KEY_VAULT_URI` | App configuration |
| `log_analytics_workspace_id` | — | Diagnostics wiring |
| `vnet_id` | — | Operational reference |
| `resource_group_name` | — | Operational reference |

---

## Environments

The two environment files in `infra/environments/` are the only place where
sizing and durability are tuned. The module defaults are themselves safe; the
tfvars push them further per environment.

| Setting | `dev.tfvars` | `prod.tfvars` |
|---|---|---|
| `location` | `eastus` | `eastus` |
| `vnet_address_space` | `10.40.0.0/20` | `10.50.0.0/20` |
| `storage_account_replication` | `LRS` | `GZRS` |
| `storage_blob_soft_delete_days` | `7` | `30` |
| `storage_container_soft_delete_days` | `7` | `30` |
| `keyvault_soft_delete_days` | `7` | `90` |
| `log_analytics_retention_days` | `30` | `365` |
| `admin_object_ids` | `[]` (fill in dev operator IDs) | `[]` (**must** populate before apply) |
| `tags.criticality` | `low` | `high` |

> ⚠️ **Before applying prod**, populate `admin_object_ids` with the AAD
> object IDs of authorized break-glass operators. Leaving the list empty
> means only the deploying principal will have data-plane access.

---

## Security posture

The configuration is designed to pass Checkov out of the box. Current scan
result against `infra/`:

```
terraform scan results:
Passed checks: 20, Failed checks: 0, Skipped checks: 2
```

The two skipped checks are documented inline on the storage account:

| Check ID | Rationale |
|---|---|
| `CKV_AZURE_206` | Replication is set per-environment via tfvars — `GZRS` in prod, `LRS` in dev. The module default cannot satisfy both. |
| `CKV_AZURE_33` | Queue-service logging is configured via the dedicated `azurerm_storage_account_queue_properties` resource (Checkov does not follow the cross-resource reference). |

Beyond Checkov, the deployment enforces:

- **No shared keys** — `shared_access_key_enabled = false` on storage; RBAC
  mode on Key Vault. Every data-plane call is AAD-authenticated.
- **No public network access** — both storage and Key Vault deny public
  traffic; access is only via private endpoints into the project VNet.
- **Defense in depth on blobs** — versioning, change feed, soft-delete on
  blobs and containers, infrastructure encryption.
- **Diagnostics everywhere** — storage, Key Vault, and the NSG all stream
  audit logs to the Log Analytics workspace.
- **Purge protection on Key Vault** — even an admin cannot purge a
  soft-deleted secret within the retention window.

---

## Validation and scanning

```bash
cd infra

terraform fmt -recursive          # auto-format
terraform init -backend=false     # download providers (no remote state needed)
terraform validate                # syntax + reference checks
checkov -d . --quiet --compact    # IaC security scan
```

The same scans run in CI through `.github/workflows/security.yml` — Checkov
and Trivy both scan the `infra/` tree on every push.

---

## Operational runbook

### First-time setup

```bash
# Sign in to the target subscription
az login
az account set --subscription <subscription-id>

# Initialize providers
cd infra
terraform init

# Review and apply for dev
terraform plan  -var-file=environments/dev.tfvars -out=dev.tfplan
terraform apply dev.tfplan
```

### Promoting to prod

1. Populate `admin_object_ids` in `prod.tfvars` (object IDs only — never
   secrets).
2. Run `terraform plan -var-file=environments/prod.tfvars -out=prod.tfplan`.
3. Have the plan reviewed before applying.
4. `terraform apply prod.tfplan`.

### Adding a new container

Edit `local.containers` in [`infra/locals.tf`](../infra/locals.tf) and add
an entry. The storage module iterates over the map, so no other change is
required. If the new container needs its own RBAC, extend the `rbac` module
inputs in `main.tf`.

### Rotating a managed identity

Managed identities themselves are immutable; rotation means deleting and
recreating the identity, which Terraform handles automatically when its
resource address is replaced. Workloads using the old client ID must be
updated to the new one — surfaced via the `*_identity_client_id` outputs.

### Destroying an environment

```bash
terraform destroy -var-file=environments/dev.tfvars
```

> ⚠️ Key Vault purge protection prevents the vault from being fully removed
> within the soft-delete window. Plan accordingly when tearing down envs
> intended to be recreated under the same name.

---

## Remote state bootstrap

Remote state is **stubbed but disabled** in `versions.tf`. To switch from
local state to an Azure-backed remote state:

```bash
# Run ONCE per subscription, outside Terraform
az group create -n tc-tfstate-rg -l eastus
az storage account create \
  -n tctfstate<unique> -g tc-tfstate-rg \
  --sku Standard_LRS --kind StorageV2 \
  --allow-blob-public-access false --min-tls-version TLS1_2
az storage container create \
  -n tfstate --account-name tctfstate<unique>
```

Then uncomment the `backend "azurerm"` block in `infra/versions.tf`, fill in
`storage_account_name`, and run `terraform init -migrate-state`.

---

## Conventions

### Naming

| Resource type | Pattern | Example |
|---|---|---|
| Resource group | `{project}-{env}-rg` | `techcart-dev-rg` |
| VNet | `{project}-{env}-vnet` | `techcart-dev-vnet` |
| Storage account | `{project}{env}{region}{rand}` (≤24 chars, lowercase, alphanumeric) | `techcartdeveus3f2a` |
| Key Vault | `{project}-{env}-kv-{rand}` (≤24 chars) | `techcart-dev-kv-7c9d` |
| Managed identity | `{project}-{env}-{role}-id` | `techcart-dev-api-id` |
| Private endpoint | `{project}-{env}-{service}-pe` | `techcart-dev-blob-pe` |

A short random suffix (`random_string` 4 chars) is appended to globally
unique resources (storage accounts, key vaults) to avoid collisions on
re-creation within the soft-delete window.

### Tags

Every resource is tagged with the merged result of `locals.common_tags` and
the user-supplied `var.tags`:

```hcl
project     = "techcart"
environment = "dev" | "prod"
managed_by  = "terraform"
repo        = "github.com/mdixon47/techcart"
owner       = "platform"
```

### Provider pins

- `terraform` `>= 1.7.0, < 2.0.0`
- `hashicorp/azurerm` `~> 4.14`
- `hashicorp/azuread` `~> 3.0`
- `hashicorp/random` `~> 3.6`

Bumps are surfaced as Dependabot PRs (the GitHub Actions / pip ecosystems
are already wired; add `terraform` to `.github/dependabot.yml` when desired).
