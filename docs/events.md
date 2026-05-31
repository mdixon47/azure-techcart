# TechCart — Infrastructure Events Log

Chronological record of every Terraform apply and destroy run against Azure.
Each entry links to the GitHub Actions run and lists the outcome and resources affected.

> **Format:** entries are newest-first within each environment section.

---

## Dev Environment

### [DESTROY] Full teardown — 2026-05-31

| Field | Value |
|---|---|
| **Date** | 2026-05-31 |
| **Time (UTC)** | 00:27:10 → 00:31:44 (4m 34s) |
| **Trigger** | Manual — `workflow_dispatch` (`action=destroy`, `environment=dev`, `confirm_destroy=destroy`) |
| **Operator** | @mdixon47 |
| **Run** | [26698888978](https://github.com/mdixon47/techcart/actions/runs/26698888978) |
| **Result** | ✅ Success |
| **State key** | `dev/techcart.tfstate` in `tctfstate378c8f89` |

**Changes:** `0 added · 0 changed · 34 destroyed`

All 34 resources provisioned in the initial apply were removed, ending with deletion of `techcart-dev-rg`. The resource group deletion took ~51s as Azure drained remaining dependencies internally.

**Issues encountered:** None.

---

### [APPLY] Initial provisioning — 2026-05-31

| Field | Value |
|---|---|
| **Date** | 2026-05-31 |
| **Time (UTC)** | 00:06:11 → 00:09:38 (3m 27s) |
| **Trigger** | Manual — `workflow_dispatch` (`action=apply`, `environment=dev`) |
| **Operator** | @mdixon47 |
| **Run** | [26698505974](https://github.com/mdixon47/techcart/actions/runs/26698505974) |
| **Result** | ✅ Success |
| **State key** | `dev/techcart.tfstate` in `tctfstate378c8f89` |

**Changes:** `34 added · 0 changed · 0 destroyed`

| Module | Resource | Name |
|---|---|---|
| root | `azurerm_resource_group` | `techcart-dev-rg` |
| identity | `azurerm_user_assigned_identity` | `techcart-dev-api-id` |
| identity | `azurerm_user_assigned_identity` | `techcart-dev-cdn-id` |
| identity | `azurerm_user_assigned_identity` | `techcart-dev-worker-id` |
| network | `azurerm_network_security_group` | `techcart-dev-pe-nsg` |
| network | `azurerm_network_security_group` | `techcart-dev-app-nsg` |
| network | `azurerm_virtual_network` | `techcart-dev-vnet` |
| network | `azurerm_subnet` | `snet-private-endpoints` |
| network | `azurerm_subnet` | `snet-app` |
| network | `azurerm_subnet_network_security_group_association` | pe → pe-nsg |
| network | `azurerm_subnet_network_security_group_association` | app → app-nsg |
| network | `azurerm_private_dns_zone` | `privatelink.blob.core.windows.net` |
| network | `azurerm_private_dns_zone` | `privatelink.vaultcore.azure.net` |
| network | `azurerm_private_dns_zone_virtual_network_link` | `techcart-dev-blob-dnslink` |
| network | `azurerm_private_dns_zone_virtual_network_link` | `techcart-dev-kv-dnslink` |
| network | `azurerm_monitor_diagnostic_setting` | `techcart-dev-pe-nsg \| to-law` |
| network | `azurerm_monitor_diagnostic_setting` | `techcart-dev-app-nsg \| to-law` |
| storage | `random_string` | suffix → `dq52` |
| storage | `azurerm_storage_account` | `techcartdeveusdq52` |
| storage | `azurerm_storage_account_queue_properties` | `techcartdeveusdq52` |
| storage | `azurerm_storage_container` | `assets` |
| storage | `azurerm_storage_container` | `uploads` |
| storage | `azurerm_private_endpoint` | `techcartdeveus-blob-pe` |
| storage | `azurerm_monitor_diagnostic_setting` | `techcartdeveusdq52/blobServices/default \| to-law` |
| keyvault | `azurerm_key_vault` | `techcart-dev-kv-bg5n` |
| keyvault | `azurerm_private_endpoint` | `techcart-dev-kv-pe` |
| keyvault | `azurerm_role_assignment` | api-id → Key Vault Secrets User |
| keyvault | `azurerm_role_assignment` | worker-id → Key Vault Secrets User |
| keyvault | `azurerm_monitor_diagnostic_setting` | `techcart-dev-kv-bg5n \| to-law` |
| monitoring | `azurerm_log_analytics_workspace` | `techcart-dev-law` |
| rbac | `azurerm_role_assignment` | api-id → Storage Blob Delegator |
| rbac | `azurerm_role_assignment` | cdn-id → Storage Blob Data Reader (assets) |
| rbac | `azurerm_role_assignment` | worker-id → Storage Blob Data Contributor (uploads) |

**Issues encountered:** None.

---

## Prod Environment

### [DESTROY] Full teardown — 2026-05-31

| Field | Value |
|---|---|
| **Date** | 2026-05-31 |
| **Time (UTC)** | 00:40:33 → 00:44:53 (4m 20s) |
| **Trigger** | Manual — `workflow_dispatch` (`action=destroy`, `environment=prod`, `confirm_destroy=destroy`) |
| **Operator** | @mdixon47 |
| **Run** | [26699132926](https://github.com/mdixon47/techcart/actions/runs/26699132926) |
| **Result** | ✅ Success |
| **State key** | `prod/techcart.tfstate` in `tctfstate378c8f89` |

**Changes:** `0 added · 0 changed · 34 destroyed`

Prod environment destroyed after it was found to have been silently auto-deployed by the push-to-main workflow trigger on `infra/**` changes. See [issues.md — Issue #13](issues.md#issue-13--resources-remaining-in-azure-console-after-dev-destroy).

**Issues encountered:** See [Issue #13](issues.md#issue-13--resources-remaining-in-azure-console-after-dev-destroy) — prod was auto-deployed unexpectedly via push-to-main CI trigger.

---

### [APPLY] Auto-provisioned by push-to-main — 2026-05-30

| Field | Value |
|---|---|
| **Date** | 2026-05-30 |
| **Trigger** | Automatic — push to `main` touching `infra/**` (multiple commits) |
| **Operator** | CI / @mdixon47 |
| **Result** | ✅ Success (unintended) |
| **State key** | `prod/techcart.tfstate` in `tctfstate378c8f89` |

**Changes:** `34 added · 0 changed · 0 destroyed`

Prod was silently provisioned by the `terraform.yml` push-to-main trigger while iterating on infrastructure and security fixes. Discovered post-destroy of dev when Azure console still showed resources. See [Issue #13](issues.md#issue-13--resources-remaining-in-azure-console-after-dev-destroy).

**Issues encountered:** See [Issue #13](issues.md#issue-13--resources-remaining-in-azure-console-after-dev-destroy).

---

## Template

```
### [APPLY|DESTROY] <description> — YYYY-MM-DD

| Field | Value |
|---|---|
| **Date** | YYYY-MM-DD |
| **Time (UTC)** | HH:MM → HH:MM (duration) |
| **Trigger** | Manual / Push to main |
| **Operator** | @username |
| **Run** | [run-id](url) |
| **Result** | ✅ Success / ❌ Failed |
| **State key** | `<env>/techcart.tfstate` |

**Changes:** `N added · N changed · N destroyed`

**Issues encountered:** None / See [issues.md](issues.md#issue-N)
```
