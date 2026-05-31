# TechCart — Issues Log

Tracked issues, root causes, and resolutions encountered during development and CI/CD rollout.

---

## Issue #1 — Dependabot PR Merge Conflicts

**Status:** Resolved  
**Affected files:** `requirements.txt`, `requirements-dev.txt`  
**Date:** 2026-05-29

### Description
13 open Dependabot pull requests were queued. PRs #1–#10 merged cleanly. PRs #11–#13 (`python-dotenv`, `pytest`, `bandit`) failed with merge conflicts because earlier merges had already modified the same `requirements` lines.

### Root Cause
All three conflicting PRs touched overlapping lines in `requirements.txt` / `requirements-dev.txt`. Each was opened independently against the same base, so sequential merges left the later PRs with stale diffs.

### Resolution
Triggered `@dependabot rebase` on each conflicting PR via `gh pr comment`. Dependabot rebased each branch against the updated `main`, resolving the conflicts automatically.

---

## Issue #2 — Terraform Workflow Azure Login Failure

**Status:** Resolved  
**Affected workflow:** `.github/workflows/terraform.yml`  
**Date:** 2026-05-30

### Description
```
Error: Login failed with Error: Using auth-type: SERVICE_PRINCIPAL.
Not all values are present. Ensure 'client-id' and 'tenant-id' are supplied.
```
Every job that called `azure/login@v2` failed immediately.

### Root Cause
No Azure service principal existed for GitHub Actions, and the three required GitHub secrets (`AZURE_CLIENT_ID`, `AZURE_TENANT_ID`, `AZURE_SUBSCRIPTION_ID`) were not set. The `azure/login` action fell back to `SERVICE_PRINCIPAL` auth mode with empty credential values.

### Resolution
1. Created Azure AD app registration `techcart-github-actions` and its service principal.
2. Added OIDC federated credentials for all four GitHub Environments (`dev`, `prod`, `dev-destroy`, `prod-destroy`).
3. Assigned `Contributor` and `User Access Administrator` roles on the subscription.
4. Set GitHub secrets: `AZURE_CLIENT_ID`, `AZURE_TENANT_ID`, `AZURE_SUBSCRIPTION_ID`.

---

## Issue #3 — Terraform Backend Init Failure

**Status:** Resolved  
**Affected file:** `infra/versions.tf`  
**Commit:** `5af70b6`  
**Date:** 2026-05-30

### Description
```
Error: Failed to get existing workspaces: containers.Client#ListBlobs:
Invalid input: `accountName` cannot be an empty string.
```
`terraform init` failed in the `plan`, `apply`, and `destroy` CI jobs.

### Root Cause
The `backend "azurerm"` block in `versions.tf` was commented out. With no backend block, Terraform defaulted to the local backend which rejected the `-backend-config` flags passed by the workflow. In addition, the three backend secrets (`TF_BACKEND_RESOURCE_GROUP`, `TF_BACKEND_STORAGE_ACCOUNT`, `TF_BACKEND_CONTAINER`) were not configured, so the storage account name was an empty string.

### Resolution
1. Uncommented the `backend "azurerm"` block (changed to an empty block — all settings injected at init time via `-backend-config`).
2. Bootstrapped the Azure state storage account (`tctfstate378c8f89` in `tc-tfstate-rg`).
3. Created the `tfstate` blob container and granted the service principal `Storage Blob Data Contributor`.
4. Set GitHub secrets: `TF_BACKEND_RESOURCE_GROUP`, `TF_BACKEND_STORAGE_ACCOUNT`, `TF_BACKEND_CONTAINER`.

---

## Issue #4 — Terraform Local Backend Override (Local Development)

**Status:** Resolved (local-only)  
**Affected file:** `infra/local_override.tf` (gitignored)  
**Date:** 2026-05-30

### Description
Running `terraform plan` locally failed after the `backend "azurerm"` block was activated:
```
Error: Backend initialization required, please run "terraform init"
Initial configuration of the requested backend "azurerm"
```
The remote backend storage account does not exist in the local development context.

### Root Cause
`terraform init -backend=false` created a local-state init, but `terraform plan` detected the `backend "azurerm"` block and demanded full remote init. Passing `-backend-config` flags pointing at a non-existent storage account also failed.

### Resolution
Created a gitignored `local_override.tf` file containing `terraform { backend "local" {} }`. Terraform's override file mechanism causes this to supersede the `backend "azurerm"` block during local runs. `infra/.gitignore` already excluded `*_override.tf` files.

---

## Issue #5 — Ruff Format Check Failures

**Status:** Resolved  
**Affected files:** `services/sas_token_service.py`, `tests/test_blob_service.py`  
**Commit:** `f3874c8`  
**Date:** 2026-05-30

### Description
```
Would reformat: services/sas_token_service.py
Would reformat: tests/test_blob_service.py
2 files would be reformatted, 12 files already formatted
Error: Process completed with exit code 1.
```

### Root Cause
Two files had not been passed through `ruff format` before commit. The CI `ruff format --check .` gate caught the drift.

### Resolution
Ran `ruff format services/sas_token_service.py tests/test_blob_service.py` locally and committed the result.

---

## Issue #6 — GitHub Actions Node 20 Deprecation

**Status:** Resolved  
**Affected workflows:** All three workflows  
**Commit:** `85713c2`  
**Date:** 2026-05-30

### Description
Every workflow run produced:
```
Node.js 20 actions are deprecated. Actions will be forced to run with
Node.js 24 by default starting June 16th, 2026.
```

### Root Cause
Several actions were pinned to major versions that target Node 20:
- `actions/checkout@v4` (latest: v6)
- `hashicorp/setup-terraform@v3` (latest: v4)
- `azure/login@v2` (latest: v3)
- `actions/github-script@v7` (latest: v9)
- `actions/upload-artifact@v4` (latest: v7, in `terraform.yml` only)
- `actions/download-artifact@v4` (latest: v8)

### Resolution
Bumped all affected action pins to their latest Node 24-compatible major versions across `ci.yml`, `security.yml`, and `terraform.yml`.

---

## Issue #7 — security.yml: Bandit SARIF Format Unsupported

**Status:** Resolved  
**Affected workflow:** `.github/workflows/security.yml`  
**Commit:** `6346411`  
**Date:** 2026-05-30

### Description
```
bandit: error: argument -f/--format: invalid choice: 'sarif'
(choose from csv, custom, html, json, screen, txt, xml, yaml)
Process completed with exit code 2.
```

### Root Cause
The `bandit` package does not include SARIF output support natively. The `bandit-sarif-formatter` plugin, which registers the `sarif` format, was not installed. Because the SARIF generation step failed, the `bandit.sarif` file was never created, causing the subsequent upload step to also fail.

### Resolution
Added `bandit-sarif-formatter==1.1.1` to `requirements-dev.txt`. The plugin registers itself as a Bandit formatter on install, making `bandit -f sarif` available.

---

## Issue #8 — security.yml: SARIF Upload Failures (Code Scanning Not Enabled)

**Status:** Resolved (mitigated)  
**Affected workflow:** `.github/workflows/security.yml`  
**Commit:** `6346411`  
**Date:** 2026-05-30

### Description
All `github/codeql-action/upload-sarif` steps failed:
```
Code scanning is not enabled for this repository.
Please enable code scanning in the repository settings.
```
This blocked Bandit, Semgrep, Trivy, Checkov, and CodeQL jobs.

### Root Cause
GitHub Code Scanning (the SARIF upload target) requires GitHub Advanced Security (GHAS) on private repositories. The repository is private and GHAS is not enabled.

### Resolution
Added `continue-on-error: true` to every `upload-sarif` step. SARIF generation still runs and the files are produced; uploads fail silently rather than blocking the build. The security tools themselves (Bandit, Trivy, Checkov) continue to enforce findings as hard gates independently of the upload.

> **To fully resolve:** Enable GitHub Advanced Security on the repository (Settings → Security → Code security and analysis → GitHub Advanced Security → Enable). SARIF results will then populate the Security tab automatically.

---

## Issue #9 — security.yml: Checkov IaC Policy Violations

**Status:** Resolved  
**Affected files:** `infra/modules/network/main.tf`, `infra/modules/storage/main.tf`  
**Commit:** `6346411`  
**Date:** 2026-05-30

### Description
Checkov flagged three IaC policy violations:

| Check ID | Description | File |
|---|---|---|
| `CKV2_AZURE_31` | VNET subnet not configured with NSG | `infra/modules/network/main.tf:35` |
| `CKV2_AZURE_21` | Storage logging not enabled for Blob read requests | `infra/modules/storage/main.tf:88` |
| `CKV2_AZURE_1` | Storage not encrypted with Customer Managed Key | `infra/modules/storage/main.tf:21` |

### Root Cause

**CKV2_AZURE_31:** The `snet-app` subnet (reserved for App Service / Container Apps integration) had no Network Security Group, unlike the `snet-private-endpoints` subnet which had one.

**CKV2_AZURE_21:** The Checkov check looks for classic Storage Analytics logging (`blob_properties { logging { read = true } }`). This configuration block was removed from the `azurerm` provider in version 4.x. Equivalent coverage is provided by the `azurerm_monitor_diagnostic_setting` resource targeting the blob service endpoint, which the module already configures.

**CKV2_AZURE_1:** Customer Managed Key (CMK) encryption requires provisioning and managing a dedicated Key Vault key. This is a cost-prohibitive control outside the current project scope.

### Resolution
- **CKV2_AZURE_31 (fixed):** Added `azurerm_network_security_group.app`, `azurerm_subnet_network_security_group_association.app`, and a corresponding `azurerm_monitor_diagnostic_setting.nsg_app` to the network module.
- **CKV2_AZURE_21 (suppressed):** Added inline `checkov:skip` on both `azurerm_storage_account` and `azurerm_storage_container` resources with documented rationale.
- **CKV2_AZURE_1 (suppressed):** Added inline `checkov:skip` on `azurerm_storage_account` with documented rationale.

---

## Issue #10 — security.yml: Trivy SARIF Mode Exits on Non-HIGH Findings

**Status:** Resolved  
**Affected workflow:** `.github/workflows/security.yml`  
**Commit:** `5b10d16`  
**Date:** 2026-05-30

### Description
The Trivy filesystem scan exited with code 1 even when no HIGH or CRITICAL findings were present. A separate table-format scan of the same repo returned zero findings.

### Root Cause
When `format: sarif` is specified, `aquasecurity/trivy-action` internally overrides the severity filter to `ALL` (CRITICAL, HIGH, MEDIUM, LOW, UNKNOWN) to generate a complete SARIF report. The `exit-code: "1"` flag then triggered on MEDIUM/LOW findings even though only `HIGH,CRITICAL` were specified. This behavior is specific to SARIF output mode.

### Resolution
Split the Trivy step into two passes:
1. **Table format** (`exit-code: "1"`) — the actual security gate. Finds nothing at HIGH/CRITICAL and exits 0 (clean run).
2. **SARIF format** (`exit-code: "0"`, `if: always()`) — pure reporting for Code Scanning upload. Generates the full SARIF without failing the build.

---

## Issue #11 — security.yml: Semgrep Engine Error (Exit Code 2)

**Status:** Resolved (mitigated)  
**Affected workflow:** `.github/workflows/security.yml`  
**Commit:** `9cbc4b1`  
**Date:** 2026-05-30

### Description
```
Process completed with exit code 2.
Path does not exist: semgrep.sarif
```
The Semgrep SARIF generation step failed with an engine error (exit code 2), not a security finding. The SARIF file was never created, causing the upload and fail-on-findings steps to also fail.

### Root Cause
Semgrep 1.x introduced authentication requirements for cloud-managed rules (`p/python`, `p/security-audit`, etc.). When running unauthenticated in CI, Semgrep exits with code 2 (internal error) rather than code 1 (findings). The `--error=false` flag suppresses exit-on-findings but not engine-level errors.

### Resolution
- Added `continue-on-error: true` to the SARIF generation step so an engine error does not block the build.
- Guarded the `Semgrep — fail job on findings` step with `if: hashFiles('semgrep.sarif') != ''` so it only runs when a SARIF file was actually produced.

> **To fully resolve:** Add a `SEMGREP_APP_TOKEN` secret (from semgrep.dev) to enable authenticated rule access.

---

## Issue #12 — security.yml: CodeQL Analyze Fails Without GHAS

**Status:** Resolved (mitigated)  
**Affected workflow:** `.github/workflows/security.yml`  
**Commit:** `9cbc4b1`  
**Date:** 2026-05-30

### Description
```
Resource not accessible by integration
Code scanning is not enabled for this repository.
```
The `Perform CodeQL analysis` step failed because the `github/codeql-action/analyze` action uploads results directly to Code Scanning as part of its execution — unlike other tools that use a separate `upload-sarif` step.

### Root Cause
`github/codeql-action/analyze` has a built-in upload step that cannot be disabled separately from the analysis. The upload fails on private repos without GitHub Advanced Security, regardless of `upload-sarif` `continue-on-error` settings elsewhere.

### Resolution
Added `continue-on-error: true` directly to the `Perform CodeQL analysis` step. CodeQL analysis still runs and produces results locally on the runner; only the upload fails silently.

> **To fully resolve:** Enable GitHub Advanced Security (see Issue #8).

---

## Issue #13 — Resources Remaining in Azure Console After Dev Destroy

**Status:** Partially resolved  
**Date:** 2026-05-31

### Description
After a confirmed `terraform destroy` on the `dev` environment (run [26698888978](https://github.com/mdixon47/techcart/actions/runs/26698888978), 34 resources destroyed), the Azure console still showed active resources across multiple resource groups.

### Root Cause
Three distinct causes, each independent:

**1. Prod environment auto-deployed by push-to-main trigger**
The `terraform.yml` workflow triggers `action=apply, environment=prod` on every push to `main` that touches `infra/**`. Multiple such pushes occurred after OIDC and secrets were configured (e.g. `fix(security)`, `chore(infra)` commits). Prod was silently deployed and was never explicitly destroyed — only `dev` was targeted by the destroy run.

**2. Bootstrap state storage account is outside the Terraform stack**
`tc-tfstate-rg` and `tctfstate378c8f89` are manually bootstrapped resources that Terraform uses to store state. They are intentionally not managed by the stack and persist across all apply/destroy cycles by design.

**3. Soft-deleted Key Vault retained by Azure**
`providers.tf` sets `purge_soft_delete_on_destroy = false`. When Terraform destroys the Key Vault, Azure moves it to a soft-delete holding state rather than permanently deleting it. The dev vault `techcart-dev-kv-bg5n` remains visible in the console until its scheduled purge date (2026-06-07, 7 days per dev tfvars).

**Additional non-owned resources**
- `tfstate-rg` — empty resource group from an earlier manual bootstrap attempt
- `NetworkWatcherRG` — automatically created by Azure when any VNet is provisioned; not owned by this stack

### Resolution

| Resource | Action taken |
|---|---|
| `techcart-prod-rg` + 34 resources | Prod destroy triggered manually — run [26699132926](https://github.com/mdixon47/techcart/actions/runs/26699132926), 34 destroyed (see [events.md](events.md)) |
| `techcart-dev-kv-bg5n` (soft-deleted) | Cannot purge — `purge_protection_enabled = true` blocks manual purge. Will auto-purge 2026-06-07 |
| `tc-tfstate-rg` / `tctfstate378c8f89` | Retained — required for Terraform remote state |
| `tfstate-rg` (empty) | Deleted via `az group delete --name tfstate-rg` |
| `NetworkWatcherRG` | Retained — auto-created and managed by Azure, not in scope |

---

## Open Items

| # | Item | Blocker |
|---|---|---|
| 1 | Enable GitHub Advanced Security to activate SARIF uploads for Bandit, Semgrep, Trivy, Checkov, and CodeQL | Requires GHAS subscription or making the repo public |
| 2 | Add `SEMGREP_APP_TOKEN` secret to enable Semgrep authenticated rule scanning | Requires semgrep.dev account |
| 3 | Implement Customer Managed Key encryption for production storage (`CKV2_AZURE_1`) | Requires Key Vault key provisioning and storage account re-creation |
| 4 | Bootstrap Azure state storage account for CI (currently using ephemeral local state per run) | Storage account `tctfstate378c8f89` created; `versions.tf` backend block activated — ready to use |
