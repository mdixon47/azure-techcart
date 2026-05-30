# TechCart — Change Log

All notable changes, verifications, and fixes made to this repository.

---

## 2026-05-29

---

### Dependabot PRs — Batch Merge

**Cause:** 13 open Dependabot pull requests had accumulated covering GitHub Actions runner versions, Python runtime dependencies, and Azure SDK packages.

**Changes:** Merged PRs #1–#10 directly. PRs #11–#13 had merge conflicts because earlier merges modified the same `requirements.txt` lines; `@dependabot rebase` was triggered on each to let Dependabot rebase against the updated `main`. All 13 were ultimately merged.

| PR | Package | Change |
|----|---------|--------|
| #1  | `docker/setup-buildx-action`   | 3 → 4        |
| #2  | `actions/upload-artifact`      | 4 → 7        |
| #3  | `docker/build-push-action`     | 6 → 7        |
| #4  | `github/codeql-action`         | 3 → 4        |
| #5  | `actions/setup-python`         | 5 → 6        |
| #6  | `azure-sdk` group              | 3-package bump |
| #7  | `pip-audit`                    | 2.7.3 → 2.10.0 |
| #8  | `ruff`                         | 0.6.9 → 0.15.15 |
| #9  | `pytest-mock`                  | 3.14.0 → 3.15.1 |
| #10 | `flask`                        | 3.0.3 → 3.1.3 |
| #11 | `python-dotenv`                | 1.0.1 → 1.2.2 |
| #12 | `pytest`                       | 8.2.2 → 8.4.2 |
| #13 | `bandit`                       | 1.7.9 → 1.9.4 |

**Verification:** `gh pr list --state open` returned zero open PRs after all rebases completed and were merged.

---

### Terraform Workflow — Verification

**Cause:** The repository contained a `terraform.yml` workflow (`44f5066`) added alongside the modular Terraform stack. A full correctness review was requested before relying on it.

**Verification:** Every trigger path was traced through the four jobs (`setup`, `validate`, `plan`, `apply`, `destroy`):

| Trigger | `environment` resolved | `action` resolved | Jobs that run |
|---------|------------------------|-------------------|---------------|
| PR → `main` | `prod` | `plan` | setup · validate · plan (posts PR comment) |
| PR → `develop` | `dev` | `plan` | setup · validate · plan (posts PR comment) |
| Push `main` | `prod` | `apply` | setup · validate · plan (artifact upload) · apply (artifact download + env gate) |
| Push `develop` | `dev` | `apply` | setup · validate · plan (artifact upload) · apply |
| Dispatch `plan` | input | `plan` | setup · validate · plan |
| Dispatch `apply` | input | `apply` | setup · validate · plan · apply |
| Dispatch `destroy` | input | `destroy` | setup · validate · destroy (plan-destroy → apply) |

Additional checks confirmed:
- `apply` always downloads the exact plan binary produced by the preceding `plan` job — no drift between plan and apply.
- `destroy` is double-gated: the `confirm_destroy` input must equal `"destroy"` **and** the GitHub Environment (`dev-destroy` / `prod-destroy`) must pass its reviewer gate before the job starts.
- `validate` runs `terraform init -backend=false` — no cloud credentials needed, fast.
- `cancel-in-progress` evaluates to `true` only for PRs; apply and destroy runs are never cancelled mid-execution.
- Plan failures propagate correctly and block the `apply` job via job dependency.

**Finding:** One blocking defect — see fix below.

---

### Fix — `infra/versions.tf`: Uncomment Terraform Backend Block

**File:** `infra/versions.tf`
**Commit:** `5af70b6`

**Cause:** The `backend "azurerm"` block was commented out with a note saying it should be enabled after bootstrap. The `plan`, `apply`, and `destroy` jobs in `terraform.yml` all run:

```
terraform init \
  -backend-config="resource_group_name=..." \
  -backend-config="storage_account_name=..." \
  -backend-config="container_name=..." \
  -backend-config="key=<env>/techcart.tfstate"
```

With no `backend` block present, Terraform silently defaults to the **local** backend. The local backend does not accept `resource_group_name`, `storage_account_name`, or `container_name` options and exits with:

```
Error: Invalid backend configuration argument
```

This would cause every cloud-auth job (`plan`, `apply`, `destroy`) to fail at the `terraform init` step.

**Fix:** Replaced the commented-out block with an active empty `backend "azurerm"` block retaining only `use_azuread_auth = true` (which does not vary per environment). All other settings (`resource_group_name`, `storage_account_name`, `container_name`, `key`) continue to be injected dynamically by CI via `-backend-config` flags sourced from GitHub secrets — the standard Terraform pattern for environment-agnostic backend configuration.

**Before:**
```hcl
# backend "azurerm" {
#   resource_group_name  = "tc-tfstate-rg"
#   storage_account_name = "tctfstate<unique>"
#   container_name       = "tfstate"
#   key                  = "techcart.tfstate"
#   use_azuread_auth     = true
# }
```

**After:**
```hcl
backend "azurerm" {
  use_azuread_auth = true
  # resource_group_name, storage_account_name, container_name, and key are
  # injected by terraform init -backend-config in CI (terraform.yml).
}
```

**Verification:** With the `backend "azurerm"` block present, `terraform init -backend-config=...` correctly targets the azurerm backend and accepts all supplied configuration options. The `validate` job is unaffected — it continues to use `terraform init -backend=false` and requires no secrets.

---

## Outstanding Setup — Required Before Workflow Goes Green

The following one-time external steps must be completed before any CI run succeeds:

### 1. Bootstrap the Azure State Storage Account

Run once per subscription (outside Terraform):

```bash
az group create -n tc-tfstate-rg -l eastus

az storage account create -n tctfstate<unique> -g tc-tfstate-rg \
    --sku Standard_LRS --kind StorageV2 \
    --allow-blob-public-access false --min-tls-version TLS1_2

az storage container create -n tfstate --account-name tctfstate<unique>
```

### 2. Configure GitHub Secrets

Add to repo Settings → Secrets and variables → Actions:

| Secret | Value |
|--------|-------|
| `AZURE_CLIENT_ID` | Federated credential client ID on the Azure service principal |
| `AZURE_TENANT_ID` | Azure AD tenant ID |
| `AZURE_SUBSCRIPTION_ID` | Target subscription ID |
| `TF_BACKEND_RESOURCE_GROUP` | `tc-tfstate-rg` |
| `TF_BACKEND_STORAGE_ACCOUNT` | `tctfstate<unique>` |
| `TF_BACKEND_CONTAINER` | `tfstate` |

### 3. Configure GitHub Environments

Create in repo Settings → Environments:

| Environment | Purpose | Recommended gates |
|-------------|---------|-------------------|
| `dev` | Dev apply gate | None required |
| `prod` | Prod apply gate | Required reviewers |
| `dev-destroy` | Dev destroy gate | Required reviewers |
| `prod-destroy` | Prod destroy gate | Required reviewers + wait timer |

### 4. Configure Azure OIDC Federated Credentials

On the Azure service principal, add federated credentials with subjects matching each environment:

```
repo:mdixon47/techcart:environment:dev
repo:mdixon47/techcart:environment:prod
repo:mdixon47/techcart:environment:dev-destroy
repo:mdixon47/techcart:environment:prod-destroy
```
