import httpx
import pytest
import respx

from scout.sources.adzuna import AdzunaSource
from scout.sources.base import RateLimiter, SourceError
from scout.sources.cache import CachedSource, DiskCache, ReplaySource

URL2 = "https://api.adzuna.com/v1/api/jobs/in/search/2"
Q = dict(title="data analyst", country="in", where="bangalore", page=2, max_days_old=30)


@respx.mock
def test_adzuna_builds_title_only_request():
    route = respx.get(URL2).mock(return_value=httpx.Response(200, json={"count": 1, "results": []}))
    AdzunaSource("id", "key", sleep=lambda s: None).search(**Q)
    p = route.calls.last.request.url.params
    assert p["title_only"] == "data analyst" and p["results_per_page"] == "50"
    assert p["sort_by"] == "date" and p["where"] == "bangalore" and p["max_days_old"] == "30"


@respx.mock
def test_adzuna_retries_429_then_succeeds():
    sleeps = []
    respx.get(URL2).mock(side_effect=[httpx.Response(429), httpx.Response(200, json={"count": 0, "results": []})])
    out = AdzunaSource("id", "key", sleep=sleeps.append).search(**Q)
    assert out["count"] == 0 and sleeps == [1]


@respx.mock
def test_adzuna_raises_after_retries_on_timeout():
    sleeps = []
    respx.get(URL2).mock(side_effect=httpx.ConnectTimeout("slow"))
    with pytest.raises(SourceError) as e:
        AdzunaSource("id", "key", sleep=sleeps.append).search(**Q)
    assert e.value.kind == "timeout" and sleeps == [1, 2, 4]


@respx.mock
def test_adzuna_4xx_is_not_retried():
    route = respx.get(URL2).mock(return_value=httpx.Response(401))
    with pytest.raises(SourceError):
        AdzunaSource("id", "key", sleep=lambda s: None).search(**Q)
    assert route.call_count == 1


def test_cache_hit_skips_inner(tmp_path):
    class Inner:
        n = 0

        def search(self, **q):
            self.n += 1
            return {"count": 5, "results": []}

    inner = Inner()
    src = CachedSource(inner, DiskCache(tmp_path))
    assert src.search(**Q) == src.search(**{**Q, "title": "  Data  Analyst "})  # normalised key
    assert inner.n == 1


def test_replay_source_missing_recording_is_explicit_error(tmp_path):
    with pytest.raises(SourceError):
        ReplaySource(DiskCache(tmp_path)).search(**Q)


def test_rate_limiter_blocks_sixth_call_in_window():
    t = {"now": 0.0}
    sleeps = []
    lim = RateLimiter(5, clock=lambda: t["now"], sleep=lambda s: (sleeps.append(s), t.update(now=t["now"] + s)))
    for _ in range(5):
        lim.wait()
    assert sleeps == []
    lim.wait()
    assert sleeps and sleeps[0] > 0
