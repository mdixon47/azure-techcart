"""
TechCart — Test Suite
----------------------
Covers the three security invariants introduced by the fix:
  1. Anonymous access is rejected (no public container/blob URL works).
  2. SAS tokens are per-blob scoped, read-only OR write-only, never both.
  3. Upload tickets enforce RBAC: wrong content type / over-size / path
     traversal all raise ValueError before a token is ever issued.
"""

from datetime import UTC, datetime
from unittest.mock import MagicMock, patch

import pytest

from config.storage_config import StorageConfig
from services.blob_service import BlobMetadata, BlobService
from services.sas_token_service import SasTokenService
from services.upload_service import UploadService

# ── Fixtures ──────────────────────────────────────────────────────────────────


@pytest.fixture()
def config() -> StorageConfig:
    return StorageConfig(
        account_name="techcarttest",
        account_url="https://techcarttest.blob.core.windows.net",
        sas_expiry_hours=1,
        sas_max_expiry_hours=24,
        default_public_access=None,  # private
        allow_shared_key_access=False,  # key-less
    )


@pytest.fixture()
def mock_sas_service(config) -> SasTokenService:
    sas = MagicMock(spec=SasTokenService)
    sas.get_read_url.return_value = (
        "https://techcarttest.blob.core.windows.net/assets/img.jpg"
        "?sp=r&se=2026-01-01T00:00:00Z&spr=https&sv=2023-11-03&sr=b&sig=FAKESIG"
    )
    sas.get_write_url.return_value = (
        "https://techcarttest.blob.core.windows.net/uploads/user-uploads/abc/xyz.jpg"
        "?sp=cw&se=2026-01-01T00:00:00Z&spr=https&sv=2023-11-03&sr=b&sig=FAKESIG"
    )
    return sas


@pytest.fixture()
def mock_blob_service(config, mock_sas_service) -> BlobService:
    with (
        patch("services.blob_service.BlobServiceClient"),
        patch("services.blob_service.DefaultAzureCredential"),
    ):
        service = BlobService(config, mock_sas_service)
        service._client = MagicMock()
        return service


@pytest.fixture()
def upload_service(config) -> UploadService:
    # UploadService tests interact with BlobService purely through its public
    # surface (get_upload_url / get_metadata), so a spec'd MagicMock is the
    # right test double — it lets us set `.return_value` without touching the
    # real Azure client wiring.
    mocked_blobs = MagicMock(spec=BlobService)
    return UploadService(config, mocked_blobs)


def _make_blob_metadata(name: str = "img.jpg", container: str = "assets") -> BlobMetadata:
    return BlobMetadata(
        name=name,
        container=container,
        size=102_400,
        content_type="image/jpeg",
        last_modified=datetime(2026, 1, 1, tzinfo=UTC),
        etag='"abc123"',
    )


# ═════════════════════════════════════════════════════════════════════════════
# 1. Anonymous access invariant
# ═════════════════════════════════════════════════════════════════════════════


class TestAnonymousAccessBlocked:
    def test_config_has_no_public_access(self, config):
        """StorageConfig must not set a public access level."""
        assert (
            config.default_public_access is None
        ), "default_public_access must be None to disable anonymous blob reads."

    def test_config_disallows_shared_key(self, config):
        """Shared-key access must be disabled; forces AAD / delegation SAS."""
        assert (
            config.allow_shared_key_access is False
        ), "allow_shared_key_access must be False to prevent key-based auth."

    def test_get_download_url_requires_blob_to_exist(self, mock_blob_service, mock_sas_service):
        """get_download_url must raise FileNotFoundError if blob is absent."""
        from azure.core.exceptions import ResourceNotFoundError

        mock_blob_service._client.get_container_client.return_value.get_blob_client.return_value.get_blob_properties.side_effect = ResourceNotFoundError(
            "not found"
        )

        with pytest.raises(FileNotFoundError, match="Blob not found"):
            mock_blob_service.get_download_url("assets", "missing.jpg")

        # Crucially: no SAS token was issued for a non-existent blob
        mock_sas_service.get_read_url.assert_not_called()


# ═════════════════════════════════════════════════════════════════════════════
# 2. SAS token scope invariants
# ═════════════════════════════════════════════════════════════════════════════


class TestSasTokenScoping:
    def test_read_url_is_returned_for_existing_blob(self, mock_blob_service, mock_sas_service):
        """A read-only SAS URL is issued once the blob is confirmed to exist."""
        mock_blob_service._client.get_container_client.return_value.get_blob_client.return_value.get_blob_properties.return_value = MagicMock(
            size=1024,
            content_settings=MagicMock(content_type="image/jpeg"),
            last_modified=datetime(2026, 1, 1, tzinfo=UTC),
            etag='"etag1"',
        )

        url = mock_blob_service.get_download_url("assets", "product/img.jpg")

        mock_sas_service.get_read_url.assert_called_once_with(
            "assets", "product/img.jpg", expiry_hours=1
        )
        assert "sp=r" in url  # read-only permission marker in fake URL

    def test_write_url_does_not_contain_read_permission(self, mock_blob_service, mock_sas_service):
        """Write SAS URL must not contain the read ('r') permission marker."""
        url = mock_blob_service.get_upload_url("uploads", "user-uploads/abc/xyz.jpg")

        mock_sas_service.get_write_url.assert_called_once()
        assert "sp=cw" in url  # create + write
        assert "sp=r" not in url  # no read permission

    def test_sas_token_expiry_respects_maximum(self):
        """SasTokenService must refuse tokens with expiry > sas_max_expiry_hours."""
        config = StorageConfig(
            account_name="tc",
            account_url="https://tc.blob.core.windows.net",
            sas_max_expiry_hours=24,
        )
        with (
            patch("services.sas_token_service.BlobServiceClient"),
            patch("services.sas_token_service.DefaultAzureCredential"),
        ):
            svc = SasTokenService(config)
            with pytest.raises(ValueError, match="exceeds maximum"):
                svc._validated_expiry(25)

    def test_sas_token_expiry_minimum_is_one_hour(self):
        config = StorageConfig(
            account_name="tc",
            account_url="https://tc.blob.core.windows.net",
        )
        with (
            patch("services.sas_token_service.BlobServiceClient"),
            patch("services.sas_token_service.DefaultAzureCredential"),
        ):
            svc = SasTokenService(config)
            with pytest.raises(ValueError, match="at least 1 hour"):
                svc._validated_expiry(0)


# ═════════════════════════════════════════════════════════════════════════════
# 3. Upload service RBAC enforcement
# ═════════════════════════════════════════════════════════════════════════════


class TestUploadServiceValidation:
    def test_rejects_disallowed_content_type(self, upload_service):
        with pytest.raises(ValueError, match="not allowed"):
            upload_service.create_upload_ticket(
                filename="malware.exe",
                content_type="application/x-msdownload",
                file_size=1024,
                user_id="user-123",
            )

    def test_rejects_oversized_file(self, upload_service):
        with pytest.raises(ValueError, match="exceeds maximum"):
            upload_service.create_upload_ticket(
                filename="big.jpg",
                content_type="image/jpeg",
                file_size=100 * 1024 * 1024,  # 100 MB — over the 50 MB cap
                user_id="user-123",
            )

    def test_rejects_path_traversal_in_filename(self, upload_service):
        with pytest.raises(ValueError, match="path traversal"):
            upload_service.create_upload_ticket(
                filename="../../../etc/passwd",
                content_type="image/jpeg",
                file_size=1024,
                user_id="user-123",
            )

    def test_valid_upload_issues_scoped_write_url(self, upload_service, mock_sas_service):
        mock_blob_service = upload_service._blobs
        mock_blob_service.get_upload_url.return_value = (
            "https://techcarttest.blob.core.windows.net/uploads/..."
            "?sp=cw&se=2026-01-01T00:00:00Z&sig=FAKE"
        )

        ticket = upload_service.create_upload_ticket(
            filename="product.jpg",
            content_type="image/jpeg",
            file_size=512 * 1024,
            user_id="user-abc",
        )

        assert ticket.ticket_id
        assert ticket.blob_path.startswith("user-uploads/")
        assert ticket.blob_path.endswith(".jpg")
        mock_blob_service.get_upload_url.assert_called_once_with(
            container="uploads",
            blob_name=ticket.blob_path,
            expiry_hours=1,
        )

    def test_blob_path_is_user_scoped(self, upload_service):
        """Two different users get different blob path prefixes."""
        upload_service._blobs.get_upload_url.return_value = "https://..."

        ticket_a = upload_service.create_upload_ticket("a.jpg", "image/jpeg", 1024, "user-A")
        ticket_b = upload_service.create_upload_ticket("b.jpg", "image/jpeg", 1024, "user-B")

        prefix_a = ticket_a.blob_path.split("/")[1]  # hash segment
        prefix_b = ticket_b.blob_path.split("/")[1]
        assert prefix_a != prefix_b, "Different users must have distinct blob path prefixes."

    def test_complete_upload_fails_for_unknown_ticket(self, upload_service):
        with pytest.raises(ValueError, match="Unknown or already-consumed ticket"):
            upload_service.complete_upload("nonexistent-ticket-id")

    def test_complete_upload_fails_if_blob_missing(self, upload_service):
        """Ticket was issued but the client never completed the PUT."""
        upload_service._blobs.get_upload_url.return_value = "https://..."
        ticket = upload_service.create_upload_ticket("x.jpg", "image/jpeg", 1024, "user-1")

        upload_service._blobs.get_metadata.side_effect = FileNotFoundError("blob not found")

        with pytest.raises(RuntimeError, match="missing blob"):
            upload_service.complete_upload(ticket.ticket_id)

    def test_ticket_is_single_use(self, upload_service):
        """Consuming a ticket a second time must fail."""
        upload_service._blobs.get_upload_url.return_value = "https://..."
        ticket = upload_service.create_upload_ticket("y.jpg", "image/jpeg", 1024, "user-2")

        upload_service._blobs.get_metadata.return_value = _make_blob_metadata(
            name=ticket.blob_path, container="uploads"
        )
        upload_service.complete_upload(ticket.ticket_id)  # first call: OK

        with pytest.raises(ValueError, match="Unknown or already-consumed ticket"):
            upload_service.complete_upload(ticket.ticket_id)  # second call: fail
