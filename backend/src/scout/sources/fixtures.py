"""In-memory source for tests and demos: maps (title, where, page) to raw pages."""
from __future__ import annotations

from .base import SourceError


class FixtureSource:
    def __init__(self, pages: dict[tuple[str, str | None, int], dict], fail_pages: dict | None = None):
        self.pages = {(t.lower(), (w or "").lower(), p): v for (t, w, p), v in pages.items()}
        self.fail_pages = fail_pages or {}  # (title, page) -> SourceError
        self.calls: list[dict] = []

    def search(self, *, title: str, country: str, where: str | None, page: int, max_days_old: int) -> dict:
        self.calls.append(dict(title=title, country=country, where=where, page=page, max_days_old=max_days_old))
        err = self.fail_pages.get((title.lower(), page))
        if err:
            raise err
        return self.pages.get((title.lower(), (where or "").lower(), page), {"count": 0, "results": []})
