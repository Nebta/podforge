"""Azure Blob Storage service for storing and serving podcast audio."""

import hashlib
import logging
from datetime import datetime, timedelta, timezone

from azure.storage.blob import (
    BlobServiceClient,
    ContentSettings,
    generate_blob_sas,
    BlobSasPermissions,
)

from app.config import settings

logger = logging.getLogger(__name__)


class BlobStorageService:
    """Manages podcast audio files in Azure Blob Storage."""

    def __init__(self):
        self.blob_service = BlobServiceClient.from_connection_string(
            settings.storage_connection_string
        )
        self.container_name = settings.storage_container
        self.container_client = self.blob_service.get_container_client(
            self.container_name
        )

    def generate_blob_name(self, url: str) -> str:
        """Generate a deterministic blob name from the source URL."""
        url_hash = hashlib.sha256(url.encode()).hexdigest()[:16]
        return f"{url_hash}.mp3"

    def exists(self, blob_name: str) -> bool:
        """Check if a podcast has already been generated for this URL."""
        blob_client = self.container_client.get_blob_client(blob_name)
        return blob_client.exists()

    def upload(
        self, blob_name: str, audio_data: bytes, title: str, source_url: str
    ) -> str:
        """Upload audio to blob storage and return the blob name."""
        blob_client = self.container_client.get_blob_client(blob_name)

        # Blob metadata must be ASCII-safe
        safe_title = title[:256].encode("ascii", errors="replace").decode("ascii")
        safe_url = source_url[:1024].encode("ascii", errors="replace").decode("ascii")

        blob_client.upload_blob(
            audio_data,
            overwrite=True,
            content_settings=ContentSettings(content_type="audio/mpeg"),
            metadata={
                "title": safe_title,
                "source_url": safe_url,
                "created_at": datetime.now(timezone.utc).isoformat(),
            },
        )

        logger.info(f"Uploaded podcast: {blob_name} ({len(audio_data)} bytes)")
        return blob_name

    def get_stream_url(self, blob_name: str, expiry_hours: int = 4) -> str:
        """Generate a SAS URL for streaming the audio."""
        account_name = self.blob_service.account_name
        account_key = self.blob_service.credential.account_key

        sas_token = generate_blob_sas(
            account_name=account_name,
            container_name=self.container_name,
            blob_name=blob_name,
            account_key=account_key,
            permission=BlobSasPermissions(read=True),
            expiry=datetime.now(timezone.utc) + timedelta(hours=expiry_hours),
        )

        return f"https://{account_name}.blob.core.windows.net/{self.container_name}/{blob_name}?{sas_token}"

    def get_download_url(self, blob_name: str) -> str:
        """Generate a SAS URL for downloading (with content-disposition)."""
        account_name = self.blob_service.account_name
        account_key = self.blob_service.credential.account_key

        sas_token = generate_blob_sas(
            account_name=account_name,
            container_name=self.container_name,
            blob_name=blob_name,
            account_key=account_key,
            permission=BlobSasPermissions(read=True),
            expiry=datetime.now(timezone.utc) + timedelta(hours=4),
            content_disposition="attachment",
        )

        return f"https://{account_name}.blob.core.windows.net/{self.container_name}/{blob_name}?{sas_token}"

    def get_metadata(self, blob_name: str) -> dict:
        """Get metadata for a stored podcast."""
        blob_client = self.container_client.get_blob_client(blob_name)
        properties = blob_client.get_blob_properties()
        return {
            "blob_name": blob_name,
            "size_bytes": properties.size,
            "created_at": properties.metadata.get("created_at", ""),
            "title": properties.metadata.get("title", ""),
            "source_url": properties.metadata.get("source_url", ""),
            "content_type": properties.content_settings.content_type,
        }

    def list_all(self) -> list[dict]:
        """List all stored podcasts with metadata."""
        blobs = self.container_client.list_blobs(include=["metadata"])
        podcasts = []
        for blob in blobs:
            meta = blob.metadata or {}
            podcasts.append({
                "podcast_id": blob.name.replace(".mp3", ""),
                "blob_name": blob.name,
                "title": meta.get("title", "Untitled"),
                "source_url": meta.get("source_url", ""),
                "created_at": meta.get("created_at", ""),
                "size_bytes": blob.size,
            })
        # Sort newest first
        podcasts.sort(key=lambda p: p["created_at"], reverse=True)
        return podcasts

    def delete(self, blob_name: str) -> None:
        """Delete a podcast from storage."""
        blob_client = self.container_client.get_blob_client(blob_name)
        blob_client.delete_blob()
        logger.info(f"Deleted podcast: {blob_name}")
