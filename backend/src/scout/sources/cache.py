"""Disk cache + record/replay wrappers so identical queries never cost an API call."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from .base import JobSource, SourceError


def query_key(*, title: str, country: str, where: str | None, page: int, max_days_old: int) -> str:
    norm = {
        "title": " ".join(title.lower().split()),
        "country": country.lower(),
        "where": " ".join((where or "").lower().split()),
        "page": page,
        "max_days_old": max_days_old,
    }
    return hashlib.sha256(json.dumps(norm, sort_keys=True).encode()).hexdigest()[:24]


class DiskCache:
    def __init__(self, directory: Path):
        self.dir = Path(directory)

    def _path(self, key: str) -> Path:
        return self.dir / f"{key}.json"

    def get(self, key: str) -> dict | None:
        p = self._path(key)
        if not p.exists():
            return None
        try:
            return json.loads(p.read_text())
        except ValueError:
            return None

    def put(self, key: str, value: dict) -> None:
        self.dir.mkdir(parents=True, exist_ok=True)
        self._path(key).write_text(json.dumps(value))


class CachedSource:
    """Read-through cache. With the recordings directory as the cache, this is record mode."""

    def __init__(self, inner: JobSource, cache: DiskCache):
        self.inner, self.cache = inner, cache

    def search(self, **q) -> dict:
        key = query_key(**q)
        hit = self.cache.get(key)
        if hit is not None:
            return hit
        raw = self.inner.search(**q)
        self.cache.put(key, raw)
        return raw


class ReplaySource:
    """Offline source: serves recordings only; a missing recording is an explicit error."""

    def __init__(self, cache: DiskCache):
        self.cache = cache

    def search(self, **q) -> dict:
        hit = self.cache.get(query_key(**q))
        if hit is None:
            raise SourceError("http", f"no recording for {q['title']!r} page {q['page']} (replay mode)")
        return hit
