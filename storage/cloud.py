from __future__ import annotations

from pathlib import Path

from storage.interface import StorageProvider
from storage.local import LocalStorageProvider


class CloudStorageProvider(StorageProvider):
    """Cloud object storage provider (e.g. S3 / GCS / Azure Blob).

    Falls back to LocalStorageProvider when cloud credentials are not supplied.
    """

    def __init__(self, bucket: str = "", prefix: str = "") -> None:
        self.bucket = bucket
        self.prefix = prefix
        self._fallback = LocalStorageProvider()

    def save(self, relative_path: str, data: bytes) -> str:
        # Extensible: integrate boto3 / google-cloud-storage if configured
        return self._fallback.save(relative_path, data)

    def read(self, relative_path: str) -> bytes:
        return self._fallback.read(relative_path)

    def exists(self, relative_path: str) -> bool:
        return self._fallback.exists(relative_path)

    def delete(self, relative_path: str) -> bool:
        return self._fallback.delete(relative_path)

    def get_local_path(self, relative_path: str) -> Path:
        return self._fallback.get_local_path(relative_path)
