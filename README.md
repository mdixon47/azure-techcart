# TechCart — Secure Azure Blob Storage API

A Flask-based asset management API for an e-commerce platform that handles
secure file uploads and downloads using **Azure Blob Storage** with
enterprise-grade security controls and a full **DevSecOps** pipeline.

[![CI](https://github.com/mdixon47/techcart/actions/workflows/ci.yml/badge.svg)](https://github.com/mdixon47/techcart/actions/workflows/ci.yml)
[![Security](https://github.com/mdixon47/techcart/actions/workflows/security.yml/badge.svg)](https://github.com/mdixon47/techcart/actions/workflows/security.yml)

---

## Table of contents

- [Overview](#overview)
- [Security architecture](#security-architecture)
- [Project layout](#project-layout)
- [Infrastructure (Terraform)](#infrastructure-terraform)
- [DevSecOps pipeline](#devsecops-pipeline)
- [Getting started](#getting-started)
- [Testing](#testing)
- [Change log](#change-log)
- [Contributing](#contributing)

---

## Overview

TechCart replaces a previously vulnerable public-blob access pattern with a
hardened, RBAC-enforced architecture. Every download or upload is gated by
an Azure AD JWT and served via a short-lived, per-blob **User Delegation SAS**
token — account keys are never exposed.

### Key capabilities

- 🔐 **No anonymous access** — all containers are private
- 🪪 **Azure AD authentication** — JWT-validated middleware on every endpoint
- 🎟️ **Short-lived SAS tokens** — 1-hour, per-blob, scoped to read **or** write
- 🛂 **RBAC enforcement** — `asset_reader`, `asset_uploader`, `asset_manager`
- 📤 **Two-step upload flow** — direct-to-blob PUT with server-side verification
- 🛡️ **Defense in depth** — shared-key access disabled, network restrictions, content-type allowlist, 50 MB cap

---

## Security architecture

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

### RBAC — principle of least privilege

| Identity | Azure role | Scope |
|---|---|---|
| API server | Storage Blob Delegator | account |
| Upload worker | Storage Blob Data Contributor | `uploads/` container |
| CDN service | Storage Blob Data Reader | `assets/` container |
| End users | (no Azure role) | gated only via app JWT + role claim |

The API server can **issue** SAS tokens but cannot **read or write** blob data
itself — preventing the API from becoming a privileged data conduit.

---

## Project layout

```
techcart/
├── api/                       # Flask blueprint — HTTP endpoints
│   └── assets_api.py
├── middleware/                # JWT validation, role enforcement
│   └── auth_middleware.py
├── services/                  # Business logic
│   ├── blob_service.py        # Blob CRUD, existence checks
│   ├── sas_token_service.py   # User-Delegation SAS issuance
│   └── upload_service.py      # Two-step upload orchestration
├── config/                    # Storage + RBAC configuration
│   ├── storage_config.py
│   └── rbac_config.py
├── scripts/                   # Operational scripts
│   └── disable_anonymous_access.py
├── tests/                     # pytest suite (15 tests)
│   └── test_blob_service.py
├── infra/                     # Terraform — Azure infrastructure
│   ├── main.tf                # Root composition (wires modules)
│   ├── variables.tf           # Typed inputs with validation
│   ├── environments/          # dev.tfvars, prod.tfvars
│   └── modules/               # network, storage, identity, rbac, keyvault, monitoring
├── docs/
│   ├── DEVSECOPS_CHANGES.md   # DevSecOps change log
│   └── TERRAFORM.md           # Infrastructure documentation
├── .github/
│   ├── dependabot.yml         # pip + actions + docker
│   └── workflows/
│       ├── ci.yml             # lint + test
│       └── security.yml       # 7 security gates
├── .pre-commit-config.yaml    # shift-left hooks
├── .gitleaks.toml             # Azure-aware secret rules
├── pyproject.toml             # Ruff, Bandit, pytest, coverage config
├── requirements.txt           # runtime only
└── requirements-dev.txt       # dev + security tooling
```

---

## Infrastructure (Terraform)

The `infra/` directory holds the Terraform configuration that provisions the
Azure resources the application depends on. The layout is modular so each
concern can evolve independently.

### Modules

| Module | Purpose |
|---|---|
| `network` | VNet, NSG, private-endpoint + app subnets, private DNS zones |
| `storage` | Hardened storage account, containers, blob private endpoint, queue logging |
| `identity` | User-assigned managed identities for `api-server`, `upload-worker`, `cdn-reader` |
| `rbac` | Role assignments enforcing the [RBAC table](#rbac--principle-of-least-privilege) |
| `keyvault` | RBAC-mode Key Vault, purge protection, private endpoint |
| `monitoring` | Log Analytics workspace + diagnostic settings on every resource |

### Security defaults

- `shared_access_key_enabled = false` — AAD/managed-identity auth only
- `public_network_access_enabled = false` — traffic flows through private endpoints
- `infrastructure_encryption_enabled = true`, `min_tls_version = TLS1_2`
- Soft-delete + versioning + change feed on blobs
- Key Vault purge protection always on (90-day retention in prod)

### Quick start

```bash
cd infra
az login
terraform init
terraform plan  -var-file=environments/dev.tfvars
terraform apply -var-file=environments/dev.tfvars
```

The outputs (`storage_account_name`, `api_identity_client_id`, `key_vault_uri`,
…) feed directly into the application's environment variables.

Full module reference, variable tables, and operational runbooks live in
[`docs/TERRAFORM.md`](docs/TERRAFORM.md).

---

## DevSecOps pipeline

Every push and pull request triggers two parallel workflows:

### `ci.yml` — Continuous Integration

- **Ruff** lint + format check
- **pytest** matrix on Python 3.11 and 3.12 with coverage
- Coverage report artifact uploaded for triage

### `security.yml` — Security Gates

| Stage | Tool | Coverage |
|---|---|---|
| SAST | **Bandit** | Python security linter (HIGH+ fails build) |
| SAST | **Semgrep** | OWASP Top 10, secrets, security-audit (pinned image) |
| SAST | **CodeQL** | GitHub-native deep analysis, `security-extended` queries |
| SCA | **pip-audit** | Runtime dependency CVE scan (`--strict`) |
| SCA | **Trivy** (fs) | Vulnerabilities, secrets, IaC misconfig in the repo tree |
| SCA | **Trivy** (image) | Container image scan (activates when a `Dockerfile` is added) |
| Secrets | **Gitleaks** | Full-history scan with custom Azure rules |
| IaC | **Checkov** | Terraform, Bicep, ARM, K8s, Dockerfile, GH Actions |

All scanners produce **SARIF** output → uploaded to the GitHub Security tab.

### Shift-left (`pre-commit`)

Local hooks catch issues **before push**:

- Ruff (lint + format)
- Bandit
- Gitleaks
- private-key detection, large-file guard, trailing whitespace, EOL fixer

### Automated maintenance

**Dependabot** opens weekly PRs for vulnerable / outdated dependencies across
three ecosystems: `pip`, `github-actions`, `docker`. Azure SDK packages are
grouped to reduce PR noise; major-version bumps require manual review.

### Failure policy

The build **fails on HIGH or CRITICAL** findings (Bandit, Trivy, Checkov,
pip-audit). Dev-dependency CVEs are reported but non-blocking. A weekly cron
(`0 6 * * 1` UTC) re-runs the full security suite to catch newly disclosed
CVEs in already-pinned dependencies.

---

## Getting started

### Prerequisites

- Python **3.11+**
- An Azure subscription with:
  - A storage account (public access disabled, shared-key disabled)
  - An AAD app registration (for the API)
  - Role assignments matching the RBAC table above

### Setup

```bash
# Clone and enter the repo
git clone https://github.com/mdixon47/techcart.git
cd techcart

# Create a venv and install everything
python3.11 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt -r requirements-dev.txt

# Install the local shift-left hooks
pre-commit install
```

### Environment variables

| Variable | Purpose |
|---|---|
| `AZURE_TENANT_ID` | AAD tenant ID (JWT issuer) |
| `AZURE_CLIENT_ID` | AAD app registration client ID (JWT audience) |
| `STORAGE_ACCOUNT_NAME` | Azure Storage account name |
| `STORAGE_ACCOUNT_URL` | `https://<account>.blob.core.windows.net` |

### Hardening an existing storage account

```bash
python scripts/disable_anonymous_access.py
```

This script disables anonymous container access and shared-key authentication
on the storage account, forcing AAD-only access.

---

## Testing

```bash
# Run the full suite with coverage
pytest

# Lint
ruff check .

# Format check
ruff format --check .

# Local security sweep (mirrors CI)
pre-commit run --all-files
```

Current state: **15 tests, all passing**, coverage baseline **42.81 %**
(threshold `fail_under = 40`, intended to ratchet upward as `api/`,
`middleware/`, and `config/rbac_config.py` gain coverage).

---

## Change log

For the full history of DevSecOps additions, bug fixes, and code-review
findings, see [`docs/DEVSECOPS_CHANGES.md`](docs/DEVSECOPS_CHANGES.md).

### Highlights

#### Infrastructure as Code added
- Modular Terraform stack (6 modules) provisioning the full Azure footprint:
  network, storage, identity, RBAC, Key Vault, monitoring
- Private endpoints + private DNS for blob and Key Vault
- Per-environment tfvars (`dev`, `prod`) with replication, retention,
  and admin object IDs tuned per environment
- Validates clean against `terraform validate` and Checkov (20 passed, 0 failed)
- Full documentation in [`docs/TERRAFORM.md`](docs/TERRAFORM.md)

#### DevSecOps tooling added
- 9 new configuration files spanning CI, security gates, Dependabot,
  pre-commit, Gitleaks, and centralized tool configuration
- 7 security scanners wired into a single workflow with SARIF reporting

#### Workflow bugs fixed during code review
- Bandit job no longer swallows its exit code (findings now actually fail CI)
- Semgrep switched from `semgrep ci` (which requires Semgrep Cloud) to
  `semgrep scan` for self-hosted use
- Trivy image SARIF upload reordered so `always()` is leftmost
- Semgrep container image pinned to a specific version

#### Application bugs fixed
- `F821` — `AuthMiddleware` forward reference in `api/assets_api.py` now
  imported under `TYPE_CHECKING`
- `B904` — Exception chaining added in `services/blob_service.py` and
  `services/upload_service.py`
- 20 cosmetic issues auto-fixed by Ruff (unused imports, sort order,
  modern `datetime.UTC` / `X | None` annotations, `collections.abc.Callable`)

#### Test-fixture bug fixed
- `upload_service` fixture in `tests/test_blob_service.py` now uses a
  `MagicMock(spec=BlobService)`, unblocking 4 tests that previously failed

---

## Contributing

1. Fork and create a feature branch off `develop`
2. Run `pre-commit run --all-files` locally before pushing
3. Open a PR against `develop`
4. CI and Security workflows must pass before review
5. Major-version dependency bumps require explicit review (Dependabot defers these)

### Recommended repository settings

- Branch protection on `main`: require CI + Security checks before merge
- Security tab: enable Code scanning, Dependabot alerts, Secret scanning, Push protection
- Required reviewers: minimum 1; force-push restricted

---

## License

Internal — not licensed for public redistribution.
