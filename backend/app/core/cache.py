"""Deterministic, content-addressed JSON disk cache under gitignored `data/cache/`."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any


def sha256_text(text: str) -> str:
    """Return 64-char lowercase hex SHA-256 of UTF-8 text."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


class DiskCache:
    """Simple namespace-partitioned JSON disk cache."""

    def __init__(self, base_dir: Path, namespace: str) -> None:
        self.root = base_dir / namespace
        self.root.mkdir(parents=True, exist_ok=True)

    def path_for(self, key: str) -> Path:
        safe_key = "".join(ch if ch.isalnum() or ch in ("-", "_", ".") else "_" for ch in key)
        if not safe_key.endswith(".json"):
            safe_key = f"{safe_key}.json"
        return self.root / safe_key

    def get(self, key: str) -> Any | None:
        path = self.path_for(key)
        if not path.exists():
            return None
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return None

    def set(self, key: str, value: Any) -> Path:
        path = self.path_for(key)
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding="utf-8")
        tmp.replace(path)
        return path

    def exists(self, key: str) -> bool:
        return self.path_for(key).exists()
