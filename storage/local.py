from __future__ import annotations

import os
from pathlib import Path

from config.settings import STORAGE_ROOT
from storage.interface import StorageProvider


class LocalStorageProvider(StorageProvider):
    def __init__(self, root_dir: Path | str | None = None) -> None:
        self.root = Path(root_dir) if root_dir else STORAGE_ROOT
        self.root.mkdir(parents=True, exist_ok=True)

    def _resolve(self, relative_path: str) -> Path:
        clean = relative_path.lstrip("/\\")
        p = (self.root / clean).resolve()
        # Prevent directory traversal
        if not p.is_relative_to(self.root.resolve()):
            raise ValueError(f"Path traversal detected: {relative_path}")
        return p

    def save(self, relative_path: str, data: bytes) -> str:
        dest = self._resolve(relative_path)
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(data)
        return str(dest)

    def read(self, relative_path: str) -> bytes:
        src = self._resolve(relative_path)
        if not src.exists():
            raise FileNotFoundError(f"File not found: {relative_path}")
        return src.read_bytes()

    def exists(self, relative_path: str) -> bool:
        return self._resolve(relative_path).exists()

    def delete(self, relative_path: str) -> bool:
        target = self._resolve(relative_path)
        if target.exists():
            target.unlink()
            return True
        return False

    def get_local_path(self, relative_path: str) -> Path:
        return self._resolve(relative_path)


# Default singleton instance
default_storage = LocalStorageProvider()
