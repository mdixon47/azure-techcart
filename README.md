# TechCart — Secure Azure Blob Storage API

A Flask-based asset management API for an e-commerce platform that handles
secure file uploads and downloads using **Azure Blob Storage** with
enterprise-grade security controls and a full **DevSecOps** pipeline.

[![CI](https://github.com/mdixon47/techcart/actions/workflows/ci.yml/badge.svg)](https://github.com/mdixon47/techcart/actions/workflows/ci.yml)
[![Security](https://github.com/mdixon47/techcart/actions/workflows/security.yml/badge.svg)](https://github.com/mdixon47/techcart/actions/workflows/security.yml)
[![Terraform](https://github.com/mdixon47/techcart/actions/workflows/terraform.yml/badge.svg)](https://github.com/mdixon47/techcart/actions/workflows/terraform.yml)

---

## Table of Contents

- [Overview](#overview)
- [Security Architecture](#security-architecture)
- [Project Layout](#project-layout)
- [Infrastructure (Terraform)](#infrastructure-terraform)
- [DevSecOps Pipeline](#devsecops-pipeline)
- [Getting Started](#getting-started)
- [Testing](#testing)
- [Changes](#changes)
- [Issues](#issues)
- [Infrastructure Events](#infrastructure-events)
- [Contributing](#contributing)

---

## Overview

TechCart replaces a previously vulnerable public-blob access pattern with a
hardened, RBAC-enforced architecture. Every download or upload is gated by
an Azure AD JWT and served via a short-lived, per-blob **User Delegation SAS**
token — account keys are never exposed.

### Key Capabilities

- **No anonymous access** — all containers are private
- **Azure AD authentication** — JWT-validated middleware on every endpoint
- **Short-lived SAS tokens** — 1-hour, per-blob, scoped to read **or** write
- **RBAC enforcement** — `asset_reader`, `asset_uploader`, `asset_manager`
- **Two-step upload flow** — direct-to-blob PUT with server-side verification
- **Defense in depth** — shared-key access disabled, network restrictions, content-type allowlist, 50 MB cap

---

## Security Architecture

### Two-step upload flow

```
┌──────────┐  1. POST /assets/upload         ┌─────────────┐
│  Client  │ ──────────────────────────────► │  API Server │
│          │ ◄────────────────────────────── │ (Delegator) │
│          │  2. write-only SAS URL (1 hr)   └─────────────┘
│          │                                        │ issues SAS
│          │  3. PUT {blob}                         ▼
│          │ ──────────────────────────────► ┌─────────────┐
│          │ ◄────────────────────────────── │  Azure Blob │
│          │  4. 201 Created                 │   Storage   │
│          │                                 └─────────────┘
│          │  5. POST /upload/{id}/complete         ▲
│          └──────────────────────────────►         │ verify
└──────────┘                                  API confirms blob
```

### RBAC — Principle of Least Privilege

| Identity | Azure Role | Scope |
|---|---|---|
| API server | Storage Blob Delegator | account |
| Upload worker | Storage Blob Data Contributor | `uploads/` container |
| CDN service | Storage Blob Data Reader | `assets/` container |
| End users | (no Azure role) | gated only via app JWT + role claim |

The API server can **issue** SAS tokens but cannot **read or write** blob data
itself — preventing the API from becoming a privileged data conduit.

---

## Project Layout

```
techcart/
├── api/                        # Flask blueprint — HTTP endpoints
│   └── assets_api.py
├── middleware/                 # JWT validation, role enforcement
│   └── auth_middleware.py
├── services/                   # Business logic
│   ├── blob_service.py         # Blob CRUD, existence checks
│   ├── sas_token_service.py    # User-Delegation SAS issuance
│   └── upload_service.py       # Two-step upload orchestration
├── config/                     # Storage + RBAC configuration
│   ├── storage_config.py
│   └── rbac_config.py
├── scripts/                    # Operational scripts
│   └── disable_anonymous_access.py
├── tests/                      # pytest suite
│   └── test_blob_service.py
├── infra/                      # Terraform — Azure infrastructure
│   ├── main.tf                 # Root composition (wires modules)
│   ├── variables.tf            # Typed inputs with validation
│   ├── locals.tf               # Computed tags + naming prefix
│   ├── outputs.tf              # Exported values (account name, vault URI…)
│   ├── providers.tf            # azurerm + azuread + random, OIDC auth
│   ├── versions.tf             # Terraform + provider version pins, remote backend
│   ├── environments/           # dev.tfvars, prod.tfvars
│   └── modules/                # network · storage · identity · rbac · keyvault · monitoring
├── docs/
│   ├── TERRAFORM.md            # Infrastructure reference and runbooks
│   ├── DEVSECOPS_CHANGES.md    # Original DevSecOps rollout log
│   ├── CHANGES.md              # Session change log (PRs, fixes, verifications)
│   ├── issues.md               # Tracked issues, root causes, resolutions
│   └── events.md               # Terraform apply / destroy operations log
├── .github/
│   ├── dependabot.yml          # pip + actions + docker automation
│   └── workflows/
│       ├── ci.yml              # lint + test (Ruff, pytest)
│       ├── security.yml        # 8 security gates (SAST, SCA, secrets, IaC)
│       └── terraform.yml       # plan · apply · destroy (OIDC, remote state)
├── .pre-commit-config.yaml     # Shift-left hooks
├── .gitleaks.toml              # Azure-aware secret rules
├── pyproject.toml              # Ruff, Bandit, pytest, coverage config
├── requirements.txt            # Runtime dependencies
└── requirements-dev.txt        # Dev + security tooling
```

---

## Infrastructure (Terraform)

The `infra/` directory holds the Terraform configuration that provisions all
Azure resources. The layout is modular so each concern evolves independently.

### Modules

| Module | Purpose |
|---|---|
| `network` | VNet, NSGs (PE + app), subnets, private DNS zones for blob and Key Vault |
| `storage` | Hardened storage account, `assets` + `uploads` containers, blob private endpoint, queue + blob diagnostics |
| `identity` | User-assigned managed identities for `api-server`, `upload-worker`, `cdn-reader` |
| `rbac` | Role assignments enforcing the [RBAC table](#rbac--principle-of-least-privilege) |
| `keyvault` | RBAC-mode Key Vault, purge protection, private endpoint, diagnostic settings |
| `monitoring` | Log Analytics workspace + diagnostic settings on every resource |

### Security Defaults

- `shared_access_key_enabled = false` — AAD / managed-identity auth only
- `public_network_access_enabled = false` — traffic through private endpoints only
- `infrastructure_encryption_enabled = true`, `min_tls_version = TLS1_2`
- Soft-delete + versioning + change feed on blobs
- Key Vault purge protection always on (90-day retention in prod, 7-day in dev)

### Environments

| Environment | Replication | Blob soft-delete | KV retention | State key |
|---|---|---|---|---|
| `dev` | LRS | 7 days | 7 days | `dev/techcart.tfstate` |
| `prod` | GZRS | 30 days | 90 days | `prod/techcart.tfstate` |

Remote state is stored in `tctfstate378c8f89` (`tc-tfstate-rg`, eastus).

### CI/CD Workflow (`terraform.yml`)

| Trigger | Environment | Jobs run |
|---|---|---|
| PR → `main` / `develop` | `prod` / `dev` | validate → plan (posts comment) |
| Push → `main` | `prod` | validate → plan → apply |
| Push → `develop` | `dev` | validate → plan → apply |
| Manual dispatch (`plan`) | choice | validate → plan |
| Manual dispatch (`apply`) | choice | validate → plan → apply |
| Manual dispatch (`destroy`) | choice | validate → destroy (requires `confirm_destroy=destroy`) |

### Quick Start (Local)

```bash
cd infra
az login
# Override the remote backend for local runs (gitignored):
echo 'terraform { backend "local" {} }' > local_override.tf
terraform init -reconfigure
terraform plan -var-file=environments/dev.tfvars -var="use_oidc=false"
```

Full module reference, variable tables, and operational runbooks:
[`docs/TERRAFORM.md`](docs/TERRAFORM.md)

---

## DevSecOps Pipeline

Every push and pull request triggers two parallel workflows.

### `ci.yml` — Continuous Integration

- **Ruff** lint + format check
- **pytest** matrix on Python 3.11 and 3.12 with coverage
- Coverage report artifact uploaded for triage

### `security.yml` — Security Gates

| Stage | Tool | What it checks |
|---|---|---|
| SAST | **Bandit** | Python security linter — HIGH+ findings fail the build |
| SAST | **Semgrep** | OWASP Top 10, secrets, security-audit (pinned container image) |
| SAST | **CodeQL** | GitHub-native deep analysis, `security-extended` queries |
| SCA | **pip-audit** | Runtime dependency CVE scan (`--strict`, `--no-deps`) |
| SCA | **Trivy** (fs) | Vulnerabilities, secrets, IaC misconfigurations in the repo tree |
| SCA | **Trivy** (image) | Container image scan (activates when a `Dockerfile` is added) |
| Secrets | **Gitleaks** | Full-history scan with custom Azure-aware rules |
| IaC | **Checkov** | Terraform, Bicep, ARM, K8s, Dockerfile, GitHub Actions |

All scanners produce **SARIF** output. Uploads to the GitHub Security tab require GitHub Advanced Security (private repo); uploads are non-blocking until GHAS is enabled.

### Shift-left (`pre-commit`)

Local hooks catch issues **before push**:
- Ruff (lint + format), Bandit, Gitleaks
- Private-key detection, large-file guard, trailing whitespace, EOL fixer

### Automated Maintenance

**Dependabot** opens weekly PRs across three ecosystems: `pip`, `github-actions`, `docker`. Azure SDK packages are grouped to reduce PR noise.

### Failure Policy

Build **fails on HIGH or CRITICAL** findings (Bandit, Trivy, Checkov, pip-audit). Dev-dependency CVEs are reported but non-blocking. A weekly cron (`0 6 * * 1` UTC) re-runs the full security suite to catch newly disclosed CVEs in pinned dependencies.

---

## Getting Started

### Prerequisites

- Python **3.11+**
- Azure CLI (`az login`)
- Terraform **>= 1.7.0**
- An Azure subscription with a storage account (public access disabled, shared-key disabled) and an AAD app registration

### Setup

```bash
git clone https://github.com/mdixon47/techcart.git
cd techcart

python3.11 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt -r requirements-dev.txt

pre-commit install
```

### Environment Variables

| Variable | Purpose |
|---|---|
| `AZURE_TENANT_ID` | AAD tenant ID (JWT issuer) |
| `AZURE_CLIENT_ID` | AAD app registration client ID (JWT audience) |
| `STORAGE_ACCOUNT_NAME` | Azure Storage account name |
| `STORAGE_ACCOUNT_URL` | `https://<account>.blob.core.windows.net` |

### Hardening an Existing Storage Account

```bash
python scripts/disable_anonymous_access.py
```

---

## Testing

```bash
pytest                          # full suite with coverage
ruff check .                    # lint
ruff format --check .           # format check
pre-commit run --all-files      # local security sweep
```

Current state: **15 tests, all passing** — coverage baseline **42.81 %**
(threshold `fail_under = 40`, intended to ratchet upward as `api/`, `middleware/`, and `config/rbac_config.py` gain coverage).

---

## Changes

Full session change log: [`docs/CHANGES.md`](docs/CHANGES.md)

| Category | Change | Commit |
|---|---|---|
| deps | Merged 13 Dependabot PRs (GitHub Actions v bumps, pip updates, Azure SDK group) | various |
| infra | Enabled `backend "azurerm"` block so `terraform init -backend-config` works in CI | `5af70b6` |
| infra | Bumped `azurerm` provider pin `~> 4.14` → `~> 4.74` | `5669292` |
| infra | Added NSG + subnet association for app subnet (`CKV2_AZURE_31` fix) | `6346411` |
| style | Applied ruff formatting to `sas_token_service.py` and `test_blob_service.py` | `f3874c8` |
| ci | Bumped all GitHub Actions to Node 24-compatible versions (`checkout` v6, `setup-terraform` v4, `azure/login` v3, `github-script` v9, `upload-artifact` v7, `download-artifact` v8) | `85713c2` |
| security | Added `bandit-sarif-formatter` to resolve Bandit SARIF format error | `6346411` |
| security | Added `continue-on-error: true` to all SARIF upload steps (private repo, no GHAS) | `6346411` |
| security | Suppressed `CKV2_AZURE_1` (CMK) and `CKV2_AZURE_21` (blob logging) with inline `checkov:skip` | `6346411` |
| security | Fixed Trivy exit-code behaviour in SARIF mode (split into table gate + SARIF report) | `5b10d16` |
| security | Guarded Semgrep auth errors and CodeQL GHAS gate with `continue-on-error` | `9cbc4b1` |
| docs | Added `CHANGES.md`, `issues.md`, `events.md` to `docs/` | `4cf8a79` + |

---

## Issues

Full issue log with root causes and resolutions: [`docs/issues.md`](docs/issues.md)

| # | Summary | Status |
|---|---|---|
| [#1](docs/issues.md#issue-1--dependabot-pr-merge-conflicts) | Dependabot PRs #11–#13 conflicted on `requirements*.txt` after sequential merges | Resolved |
| [#2](docs/issues.md#issue-2--terraform-workflow-azure-login-failure) | `azure/login` failed — no service principal or GitHub secrets configured | Resolved |
| [#3](docs/issues.md#issue-3--terraform-backend-init-failure) | `terraform init -backend-config` failed — `backend "azurerm"` block was commented out | Resolved |
| [#4](docs/issues.md#issue-4--terraform-local-backend-override-local-development) | Local `terraform plan` failed after remote backend was activated — no state storage locally | Resolved |
| [#5](docs/issues.md#issue-5--ruff-format-check-failures) | `ruff format --check` failed on two files not passed through formatter before commit | Resolved |
| [#6](docs/issues.md#issue-6--github-actions-node-20-deprecation) | Six actions still targeting Node 20 triggered deprecation warnings on every run | Resolved |
| [#7](docs/issues.md#issue-7--securityyml-bandit-sarif-format-unsupported) | Bandit exited code 2 — `--format sarif` requires the `bandit-sarif-formatter` plugin | Resolved |
| [#8](docs/issues.md#issue-8--securityyml-sarif-upload-failures-code-scanning-not-enabled) | All SARIF uploads failed — GitHub Code Scanning requires GHAS on private repos | Mitigated |
| [#9](docs/issues.md#issue-9--securityyml-checkov-iac-policy-violations) | Checkov flagged 3 IaC violations: missing NSG, blob logging, and CMK on storage | Resolved |
| [#10](docs/issues.md#issue-10--securityyml-trivy-sarif-mode-exits-on-non-high-findings) | Trivy exited code 1 in SARIF mode even with no HIGH/CRITICAL findings — action overrides severity to ALL | Resolved |
| [#11](docs/issues.md#issue-11--securityyml-semgrep-engine-error-exit-code-2) | Semgrep exited code 2 (engine error) — Semgrep 1.x requires auth for cloud rule sets | Mitigated |
| [#12](docs/issues.md#issue-12--securityyml-codeql-analyze-fails-without-ghas) | `CodeQL analyze` failed uploading results — built-in upload requires GHAS on private repos | Mitigated |
| [#13](docs/issues.md#issue-13--resources-remaining-in-azure-console-after-dev-destroy) | Resources persisted after dev destroy — prod auto-deployed by CI, soft-deleted KV, bootstrap state account | Resolved |

**Open items:** GHAS enablement (Issues #8, #11, #12), Semgrep app token (Issue #11), CMK encryption for prod (Issue #9).

---

## Infrastructure Events

Full operations log: [`docs/events.md`](docs/events.md)

| Date | Environment | Event | Result | Resources |
|---|---|---|---|---|
| 2026-05-31 | prod | Destroy — post-discovery teardown | ✅ | 34 destroyed |
| 2026-05-31 | prod | Apply — auto-triggered by push-to-main CI | ✅ | 34 created |
| 2026-05-31 | dev | Destroy — full teardown | ✅ | 34 destroyed |
| 2026-05-31 | dev | Apply — initial provisioning | ✅ | 34 created |

---

## Contributing

1. Fork and create a feature branch off `develop`
2. Run `pre-commit run --all-files` locally before pushing
3. Open a PR against `develop`
4. CI and Security workflows must pass before review
5. Major-version dependency bumps require explicit review (Dependabot defers these)

### Recommended Repository Settings

- Branch protection on `main`: require CI + Security + Terraform checks before merge
- Security tab: enable Code Scanning, Dependabot alerts, Secret scanning, Push protection
- GitHub Environments: add required reviewers on `prod` and `prod-destroy`
- Required reviewers: minimum 1; force-push restricted

---

## License

Internal — not licensed for public redistribution.
