# ─────────────────────────────────────────────────────────────────────────────
# RBAC module — role assignments per README invariants
#
#   api-server      → Storage Blob Delegator on the STORAGE ACCOUNT
#                     (issues user-delegation SAS; cannot read/write blobs)
#   upload-worker   → Storage Blob Data Contributor on UPLOADS container only
#   cdn-reader      → Storage Blob Data Reader on ASSETS container only
#
# Break-glass admins (admin_object_ids) receive Storage Blob Data Owner at the
# account scope.  Keep this list short and audited.
# ─────────────────────────────────────────────────────────────────────────────

# api-server — issues SAS only.
resource "azurerm_role_assignment" "api_delegator" {
  scope                = var.storage_account_id
  role_definition_name = "Storage Blob Delegator"
  principal_id         = var.api_principal_id
  description          = "API server issues user-delegation SAS; no data plane access."
}

# upload-worker — read/write uploads container only.
resource "azurerm_role_assignment" "worker_uploads" {
  scope                = var.uploads_container_id
  role_definition_name = "Storage Blob Data Contributor"
  principal_id         = var.worker_principal_id
  description          = "Upload worker validates + promotes blobs in uploads/."
}

# cdn-reader — read assets container only.
resource "azurerm_role_assignment" "cdn_assets" {
  scope                = var.assets_container_id
  role_definition_name = "Storage Blob Data Reader"
  principal_id         = var.cdn_principal_id
  description          = "CDN reads published assets only."
}

# Break-glass administrators.
resource "azurerm_role_assignment" "admin_blob_owner" {
  for_each             = toset(var.admin_object_ids)
  scope                = var.storage_account_id
  role_definition_name = "Storage Blob Data Owner"
  principal_id         = each.value
  description          = "Break-glass operator access."
}
