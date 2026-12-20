"""Originals kept by content hash, so a marker's id brings the exact text back from any process."""

from __future__ import annotations

import hashlib
import os
import sys
import time
from pathlib import Path


def default_dir() -> Path:
    base = os.environ.get("TC_STORE") or os.environ.get("XDG_CACHE_HOME") or str(Path.home() / ".cache")
    return Path(base) if os.environ.get("TC_STORE") else Path(base) / "token-compressor"


class AmbiguousId(LookupError):
    pass


class Store:
    def __init__(self, path: Path | None = None, ttl_days: int = 14) -> None:
        self.path = path or default_dir()
        self.ttl = ttl_days * 86400

    def put(self, text: str) -> str:
        key = hashlib.sha256(text.encode("utf-8")).hexdigest()
        self.path.mkdir(parents=True, exist_ok=True)
        if sys.platform != "win32":
            os.chmod(self.path, 0o700)
        target = self.path / f"{key}.txt"
        if not target.exists():
            tmp = self.path / f".{key}.{os.getpid()}.tmp"
            fd = os.open(tmp, os.O_CREAT | os.O_WRONLY | os.O_TRUNC, 0o600)
            with os.fdopen(fd, "w", encoding="utf-8", newline="") as f:
                f.write(text)
            os.replace(tmp, target)
        return key

    def get(self, ident: str) -> str | None:
        """The original for an id of six or more hex characters. None when it is not there; AmbiguousId when two match."""
        if len(ident) < 6 or any(c not in "0123456789abcdef" for c in ident) or not self.path.is_dir():
            return None
        hits = [p for p in self.path.glob(f"{ident}*.txt")]
        if len(hits) > 1:
            raise AmbiguousId(f"{ident} matches {len(hits)} stored originals; use more characters")
        return hits[0].read_text(encoding="utf-8") if hits else None

    def prune(self) -> int:
        n = 0
        if not self.path.is_dir():
            return 0
        for p in self.path.glob("*.txt"):
            if time.time() - p.stat().st_mtime > self.ttl:
                p.unlink(missing_ok=True)
                n += 1
        return n
