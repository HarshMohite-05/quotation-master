from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path


class StorageProvider(ABC):
    """Abstract interface for local or cloud object storage."""

    @abstractmethod
    def save(self, relative_path: str, data: bytes) -> str:
        """Saves bytes to relative path and returns stored path or URI."""
        pass

    @abstractmethod
    def read(self, relative_path: str) -> bytes:
        """Reads and returns bytes from relative path."""
        pass

    @abstractmethod
    def exists(self, relative_path: str) -> bool:
        """Checks if file exists."""
        pass

    @abstractmethod
    def delete(self, relative_path: str) -> bool:
        """Deletes file at relative path."""
        pass

    @abstractmethod
    def get_local_path(self, relative_path: str) -> Path:
        """Returns local filesystem Path for tools requiring local paths (e.g. docx/pdf)."""
        pass
