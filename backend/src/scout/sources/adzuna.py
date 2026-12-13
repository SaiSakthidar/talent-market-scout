"""Live Adzuna client: title_only search, 50/page, retries with backoff."""
from __future__ import annotations

import time
from typing import Callable

import httpx

from .base import RateLimiter, SourceError

BASE = "https://api.adzuna.com/v1/api/jobs"
PAGE_SIZE = 50  # hard cap: larger values are silently truncated to 50 (verified)


class AdzunaSource:
    def __init__(
        self,
        app_id: str,
        app_key: str,
        client: httpx.Client | None = None,
        limiter: RateLimiter | None = None,
        retries: int = 3,
        sleep: Callable[[float], None] = time.sleep,
    ):
        self.app_id, self.app_key = app_id, app_key
        self.client = client or httpx.Client(timeout=20)
        self.limiter = limiter
        self.retries = retries
        self.sleep = sleep

    def search(
        self, *, title: str, country: str, where: str | None, page: int, max_days_old: int
    ) -> dict:
        params = {
            "app_id": self.app_id,
            "app_key": self.app_key,
            "title_only": title,
            "results_per_page": PAGE_SIZE,
            "max_days_old": max_days_old,
            "sort_by": "date",
            "content-type": "application/json",
        }
        if where:
            params["where"] = where
        url = f"{BASE}/{country}/search/{page}"
        last: SourceError | None = None
        for attempt in range(self.retries + 1):
            if attempt:
                self.sleep(2 ** (attempt - 1))  # 1s, 2s, 4s
            if self.limiter:
                self.limiter.wait()
            try:
                r = self.client.get(url, params=params)
            except httpx.TimeoutException:
                last = SourceError("timeout", "Adzuna request timed out")
                continue
            except httpx.HTTPError as e:
                last = SourceError("http", f"network error: {type(e).__name__}")
                continue
            if r.status_code == 429:
                last = SourceError("rate_limited", "Adzuna rate limit hit (HTTP 429)")
                continue
            if r.status_code >= 500:
                last = SourceError("http", f"Adzuna server error (HTTP {r.status_code})")
                continue
            if r.status_code != 200:
                raise SourceError("http", f"Adzuna returned HTTP {r.status_code}")  # no retry (4xx)
            try:
                return r.json()
            except ValueError:
                last = SourceError("http", "Adzuna returned invalid JSON")
        raise last or SourceError("http", "unknown Adzuna failure")
