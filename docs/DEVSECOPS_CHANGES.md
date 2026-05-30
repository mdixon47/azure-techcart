# DevSecOps — Changes & Fixes

This document records every change made while introducing DevSecOps tooling to
the TechCart project, along with the bugs surfaced and fixed during the rollout.

---

## 1. Files added

| File | Purpose |
|---|---|
| `.github/workflows/ci.yml` | Lint (Ruff) + pytest matrix on Python 3.11 & 3.12 with coverage |
| `.github/workflows/security.yml` | Bandit · Semgrep · pip-audit · Gitleaks · CodeQL · Trivy (fs + image) · Checkov |
| `.github/dependabot.yml` | Weekly automated PRs for pip, GitHub Actions, and Docker images |
| `.pre-commit-config.yaml` | Local shift-left hooks: Ruff, Bandit, Gitleaks, private-key detection |
| `.gitleaks.toml` | Custom rules for Azure SAS tokens, connection strings, account keys |
| `pyproject.toml` | Centralized Ruff, Bandit, pytest, coverage configuration |
| `requirements-dev.txt` | Pinned dev & security tooling versions |
| `.gitignore` | Python, venv, test/coverage artifacts, security outputs, secrets, IDE files |
| `docs/DEVSECOPS_CHANGES.md` | This document |

## 2. Files updated

| File | Change |
|---|---|
| `requirements.txt` | Removed test deps (pytest, pytest-mock) — moved to `requirements-dev.txt` |
| `tests/test_blob_service.py` | Fixed `upload_service` fixture to inject a `MagicMock(spec=BlobService)` |
| `api/assets_api.py` | Fixed F821, removed unused `os` import, added `TYPE_CHECKING` block |
| `services/blob_service.py` | Added `raise ... from err` exception chaining (B904) |
| `services/upload_service.py` | Added `raise ... from err` exception chaining (B904) |
| `config/rbac_config.py` | Auto-formatted (imports, line endings) |
| `config/storage_config.py` | Auto-formatted |
| `middleware/auth_middleware.py` | Auto-formatted + modernized imports (`Callable` from `collections.abc`) |
| `scripts/disable_anonymous_access.py` | Auto-formatted |
| `services/sas_token_service.py` | Auto-formatted |

---

## 3. DevSecOps pipeline overview

```
┌────────────────────────────────────────────────────────────────────────┐
│  git push  /  pull_request  →  .github/workflows/                      │
├────────────────────────────────────────────────────────────────────────┤
│                                                                        │
│  ci.yml                       security.yml                             │
│  ─────────                    ───────────────                          │
│  • Ruff lint                  • Bandit          (SAST)                 │
│  • Ruff format                • Semgrep         (SAST)                 │
│  • pytest 3.11                • pip-audit       (SCA / CVE)            │
│  • pytest 3.12                • Gitleaks        (secrets)              │
│  • coverage ≥ 40%             • CodeQL          (SAST)                 │
│                               • Trivy fs        (vuln + IaC + secret)  │
│                               • Trivy image     (if Dockerfile exists) │
│                               • Checkov         (IaC + GH Actions)     │
│                                                                        │
│  All SARIF outputs → GitHub Security tab                               │
└────────────────────────────────────────────────────────────────────────┘
```

### Failure policy

- **Fail the build** on HIGH or CRITICAL findings (`severity-level high` for Bandit, `--severity HIGH,CRITICAL` for Trivy, `soft_fail: false` for Checkov, `--strict` for pip-audit).
- Dev-dependency CVEs are reported but not blocking (intentional).
- Weekly cron (`0 6 * * 1` UTC) re-runs the full security suite to catch newly disclosed CVEs in already-pinned dependencies.

---

## 4. Bugs found & fixed during code review

### 🔴 Critical — DevSecOps workflow bugs

| # | File | Bug | Fix |
|---|---|---|---|
| 1 | `security.yml` Bandit job | `\|\| EXITCODE=$?` swallowed the exit code, then `test -f bandit.sarif` always passed → Bandit findings never failed the build, contradicting the documented "fail on HIGH+" policy. | Split into two steps: (a) SARIF-producing run with `--exit-zero` that always uploads to the Security tab, (b) a second enforcement run without `--exit-zero` that actually fails the job. |
| 2 | `security.yml` Semgrep job | Used `semgrep ci`, which requires `SEMGREP_APP_TOKEN` (Semgrep Cloud). `--severity` is a `scan` subcommand flag, not `ci`. | Switched to `semgrep scan` with proper `--severity ERROR --severity WARNING` and a second enforcement step using `--error`. |
| 3 | `security.yml` Trivy image upload | `if: steps.check.outputs.found == 'true' && always()` — `always()` was not leftmost, so the implicit `success()` guard skipped the SARIF upload exactly when a Trivy failure made it most useful. | Reordered to `if: always() && steps.check.outputs.found == 'true'`. |
| 4 | `security.yml` Semgrep container | `semgrep/semgrep:latest` — supply-chain risk; unverifiable image. | Pinned to `semgrep/semgrep:1.164.0`; added the `docker` ecosystem to Dependabot for automated bumps. |

### 🟠 Pre-existing application bugs surfaced by the new tooling

| # | File | Rule | Severity | Fix |
|---|---|---|---|---|
| 5 | `api/assets_api.py:34` | `F821` undefined-name | 🔴 Potential bug | `_auth: "AuthMiddleware \| None"` referenced an unimported class. Added `if TYPE_CHECKING: from middleware.auth_middleware import AuthMiddleware`. |
| 6 | `api/assets_api.py:16` | `F401` unused-import | 🟡 | Removed unused `import os`. |
| 7 | `services/blob_service.py:137` | `B904` | 🟡 | Changed `raise FileNotFoundError(...)` to `raise FileNotFoundError(...) from err` to preserve the exception chain. |
| 8 | `services/upload_service.py:127` | `B904` | 🟡 | Same fix as above for the `complete_upload` path. |

### 🟢 Pre-existing code-style issues auto-fixed by `ruff --fix`

20 issues across multiple files: `I001` (unsorted imports), `F401` (unused imports), `UP017` (`timezone.utc` → `datetime.UTC`), `UP035` (deprecated `typing.Callable` → `collections.abc.Callable`), `UP007` (`Optional[X]` → `X | None`). All applied via `ruff check . --fix`.

### 🐛 Test-fixture bug fixed earlier in the rollout

The original `upload_service` fixture in `tests/test_blob_service.py` injected a real `BlobService` instance with only `_client` mocked. Four tests in `TestUploadServiceValidation` assumed `upload_service._blobs.get_upload_url` was a `Mock` and attempted to set `.return_value`, which fails on a real method. Replaced with:

```python
@pytest.fixture()
def upload_service(config) -> UploadService:
    mocked_blobs = MagicMock(spec=BlobService)
    return UploadService(config, mocked_blobs)
```

---

## 5. Verification results

After all fixes:

```
ruff check .                  →  All checks passed!
ruff format --check .         →  14 files already formatted
pytest -v                     →  15 passed
bandit -c pyproject.toml -r…  →  0 issues at Medium/High/Critical
```

Coverage threshold (`fail_under = 40`) reflects the current baseline of 42.81 %; intended to ratchet upward as untested modules (`api/`, `middleware/`, `config/rbac_config.py`) gain coverage.

---

## 6. Contributor setup

```bash
# One-time
python3.11 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt -r requirements-dev.txt
pre-commit install

# Day-to-day
ruff check .                # lint
ruff format .               # auto-format
pytest                      # tests
pre-commit run --all-files  # full local shift-left sweep
```

---

## 7. Recommended GitHub repository settings

1. **Branch protection (`main`)**: require all CI + Security jobs to pass before merge.
2. **Security tab**: enable Code scanning, Dependabot alerts, Secret scanning, Push protection.
3. **Required reviewers**: at least 1; restrict force-push.
4. **Dependabot auto-merge** (optional): enable for patch-level security updates.
