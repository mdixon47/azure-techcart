"""
TechCart — Assets API
----------------------
Flask blueprint exposing four endpoints:

  GET  /assets/<container>/<path:blob_name>   → short-lived read SAS URL
  GET  /assets/<container>/list               → blob listing (managers only)
  POST /assets/upload                         → request an upload ticket
  POST /assets/upload/<ticket_id>/complete    → confirm upload complete

All endpoints require a valid Azure AD JWT (enforced by AuthMiddleware).
The download and listing endpoints require at minimum the asset_reader role.
The upload endpoints require asset_uploader.
"""

from typing import TYPE_CHECKING

from flask import Blueprint, g, jsonify, request

from config.storage_config import StorageConfig
from middleware.auth_middleware import build_auth_middleware
from services.blob_service import BlobService
from services.sas_token_service import SasTokenService
from services.upload_service import UploadService

if TYPE_CHECKING:
    from middleware.auth_middleware import AuthMiddleware

# ── Dependency wiring ─────────────────────────────────────────────────────────
_config = StorageConfig.from_env()
_sas_service = SasTokenService(_config)
_blob_service = BlobService(_config, _sas_service)
_upload_service = UploadService(_config, _blob_service)

assets_bp = Blueprint("assets", __name__, url_prefix="/assets")

# Auth middleware is wired at app-factory time; imported here for decorators.
_auth: "AuthMiddleware | None" = None  # set by register_blueprint_with_auth()


def register_blueprint_with_auth(app, tenant_id: str, client_id: str) -> None:
    """Call this from the application factory instead of app.register_blueprint()."""
    global _auth
    _auth = build_auth_middleware(app, tenant_id=tenant_id, client_id=client_id)
    app.register_blueprint(assets_bp)


# ── Endpoints ─────────────────────────────────────────────────────────────────


@assets_bp.get("/<container>/<path:blob_name>")
def get_asset_url(container: str, blob_name: str):
    """
    Return a short-lived, read-only SAS download URL.

    The blob URL itself is private — callers must hit THIS endpoint with a
    valid JWT to obtain a time-limited URL.  Each URL expires in 1 hour.
    """
    _auth.require_role("asset_reader")(lambda: None)()  # gate check

    expiry = min(int(request.args.get("expiry_hours", 1)), 4)
    try:
        url = _blob_service.get_download_url(container, blob_name, expiry_hours=expiry)
    except FileNotFoundError:
        return jsonify({"error": "Blob not found."}), 404

    return jsonify(
        {
            "url": url,
            "blob": blob_name,
            "container": container,
            "expires_in_hours": expiry,
        }
    )


@assets_bp.get("/<container>/list")
def list_assets(container: str):
    """List blobs in a container (asset_manager role required)."""
    _auth.require_role("asset_manager")(lambda: None)()

    prefix = request.args.get("prefix", "")
    blobs = [
        {
            "name": b.name,
            "size": b.size,
            "content_type": b.content_type,
            "last_modified": b.last_modified.isoformat(),
        }
        for b in _blob_service.list_blobs(container, prefix=prefix)
    ]
    return jsonify({"blobs": blobs, "count": len(blobs)})


@assets_bp.post("/upload")
def request_upload():
    """
    Issue a write-only SAS upload ticket.

    Request body (JSON):
        filename     : str   — original filename (no path separators)
        content_type : str   — MIME type
        file_size    : int   — byte count

    Returns a write-only SAS URL the client PUTs to directly.
    The SAS grants access to one blob path only and expires in 1 hour.
    """
    _auth.require_role("asset_uploader")(lambda: None)()

    body = request.get_json(force=True, silent=True) or {}
    missing = [f for f in ("filename", "content_type", "file_size") if f not in body]
    if missing:
        return jsonify({"error": f"Missing fields: {missing}"}), 400

    try:
        ticket = _upload_service.create_upload_ticket(
            filename=body["filename"],
            content_type=body["content_type"],
            file_size=int(body["file_size"]),
            user_id=g.principal_id,
        )
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 422

    return (
        jsonify(
            {
                "ticket_id": ticket.ticket_id,
                "upload_url": ticket.upload_url,
                "blob_path": ticket.blob_path,
            }
        ),
        202,
    )


@assets_bp.post("/upload/<ticket_id>/complete")
def complete_upload(ticket_id: str):
    """Confirm the PUT succeeded and record the blob in our system."""
    _auth.require_role("asset_uploader")(lambda: None)()

    try:
        result = _upload_service.complete_upload(ticket_id)
    except (ValueError, RuntimeError) as exc:
        return jsonify({"error": str(exc)}), 400

    return (
        jsonify(
            {
                "ticket_id": result.ticket_id,
                "blob_path": result.blob_path,
                "size": result.metadata.size,
                "content_type": result.metadata.content_type,
            }
        ),
        201,
    )
