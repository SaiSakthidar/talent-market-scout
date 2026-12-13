"""All numbers in the brief are computed here, in Python, from fetched postings."""
from __future__ import annotations

import math
from collections import Counter
from datetime import datetime

from .dedupe import normalise_company
from .salary import salary_stats
from .schemas import BatchSkills, Confidence, MarketStats, OutlookDriver, Posting, SkillStat

_ALIASES = {
    "postgres": "PostgreSQL", "postgresql": "PostgreSQL", "psql": "PostgreSQL",
    "ms excel": "Excel", "microsoft excel": "Excel", "excel": "Excel", "advanced excel": "Excel",
    "powerbi": "Power BI", "power bi": "Power BI", "microsoft power bi": "Power BI",
    "js": "JavaScript", "javascript": "JavaScript", "node": "Node.js", "nodejs": "Node.js",
    "k8s": "Kubernetes", "kubernetes": "Kubernetes", "gcp": "Google Cloud",
    "google cloud platform": "Google Cloud", "amazon web services": "AWS", "aws": "AWS",
    "sql": "SQL", "t-sql": "SQL", "mysql": "MySQL", "python": "Python", "tableau": "Tableau",
    "ml": "Machine Learning", "machine learning": "Machine Learning", "r": "R",
}


def canonical_skill(name: str) -> str:
    key = " ".join(name.strip().split())
    low = key.lower()
    if low in _ALIASES:
        return _ALIASES[low]
    return key if any(c.isupper() for c in key[1:]) else key.title() if low == key else key


def volume_confidence(n: int) -> Confidence:
    return "high" if n >= 30 else "medium" if n >= 10 else "low"


def skill_confidence(count: int, share: float) -> Confidence:
    if count >= 30 and share >= 0.25:
        return "high"
    return "medium" if count >= 10 else "low"


def skill_stats(batches: list[BatchSkills], n_core: int, top: int = 10) -> list[SkillStat]:
    """Count each skill once per posting (a posting is counted once across batches)."""
    per_posting: dict[str, set[str]] = {}
    for b in batches:
        for item in b.items:
            per_posting.setdefault(item.posting_id, set()).update(
                canonical_skill(s) for s in item.skills if s.strip()
            )
    counts = Counter(s for skills in per_posting.values() for s in skills)
    denom = max(n_core, 1)
    return [
        SkillStat(name=n, count=c, share=c / denom, confidence=skill_confidence(c, c / denom))
        for n, c in counts.most_common(top)
    ]


SCOPE_ANCHORS = {"city": (30, 400), "state": (100, 1200), "country": (300, 5000)}  # judgement calls, see docs/assumptions.md
SCOPE_LABEL = {"city": "city", "state": "state-wide", "country": "nationwide"}
MIN_SIGNAL_SAMPLE = 25  # fewer demand postings than this and the heavy-hiring signals are not trusted
HIGH, LOW = 0.67, 0.33


def demand_intensity(total: int, scope: str) -> float:
    """Log-scale position of the job API's total matches between 'quiet' and 'busy' for this scope."""
    lo, hi = SCOPE_ANCHORS[scope]
    return max(0.0, min(1.0, math.log(max(total, 1) / lo) / math.log(hi / lo)))


def difficulty_signals(repost_share: float, per_employer: float, top5_share: float) -> dict[str, float]:
    clip = lambda x: max(0.0, min(1.0, x))
    return {
        "repeat postings": clip((repost_share - 0.05) / 0.20),
        "bulk hiring": clip((per_employer - 1.0) / 2.0),
        "few employers dominate": clip((top5_share - 0.15) / 0.35),
    }


def outlook(
    core: int, demand: int, employers: int, total_matches: int, scope: str, capped: bool,
    repost_share: float, per_employer: float, top5_share: float,
) -> tuple[str, float, Confidence, list[OutlookDriver], int]:
    """Demand-side verdict. Default Competitive; 'Hard to fill' needs high demand for the scope AND at least
    two heavy-hiring signals; 'Favourable' needs low demand, no signals, a trustworthy total and a big enough
    sample. Candidate supply is never measured, so confidence never exceeds medium."""
    intensity = demand_intensity(total_matches, scope)
    trusted = demand >= MIN_SIGNAL_SAMPLE
    sig = difficulty_signals(repost_share, per_employer, top5_share) if trusted else {}
    fired = [k for k, v in sig.items() if v >= 0.5]
    level = "high" if intensity >= HIGH else "low" if intensity < LOW else "moderate"
    drivers = [
        OutlookDriver(
            label="Demand for this search area",
            detail=f"{total_matches:,} matching postings for a {SCOPE_LABEL[scope]} search" + (" (at least: the search was cut off)" if capped else ""),
            rating=level,
        ),
        OutlookDriver(label="Repeat postings", detail=f"{round(repost_share * 100)}% of listings were the same ad published again" if trusted else "too few postings to judge",
                      rating="n/a" if not trusted else "elevated" if "repeat postings" in fired else "normal"),
        OutlookDriver(label="Bulk hiring", detail=f"{per_employer:.1f} openings per employer on average across {employers} employers" if trusted else "too few postings to judge",
                      rating="n/a" if not trusted else "elevated" if "bulk hiring" in fired else "normal"),
        OutlookDriver(label="Concentration", detail=f"the five largest employers hold {round(top5_share * 100)}% of postings" if trusted else "too few postings to judge",
                      rating="n/a" if not trusted else "elevated" if "few employers dominate" in fired else "normal"),
    ]
    if core < 10:
        return "Competitive", intensity, "low", drivers, len(fired)
    if intensity >= HIGH and len(fired) >= 2:
        verdict = "Hard to fill"
    elif intensity < LOW and not fired and trusted and not capped:
        verdict = "Favourable"
    else:
        verdict = "Competitive"
    confidence: Confidence = "medium" if (trusted and not capped and core >= 30) else "low"
    return verdict, intensity, confidence, drivers, len(fired)


def aggregate(
    postings: list[Posting],
    batches: list[BatchSkills],
    counts: dict[str, int],
    duplicates_merged: int,
    capped: bool,
    currency: str,
    now: datetime,
    source_currency: str | None = None,
    scope: str = "city",
    reposts_merged: int | None = None,
) -> MarketStats:
    core = [p for p in postings if p.family == "core"]
    sibling = [p for p in postings if p.family == "sibling"]
    excluded = [p for p in postings if p.family == "other"]
    demand = core + sibling

    employers: Counter[str] = Counter()
    display: dict[str, str] = {}
    for p in demand:
        k = normalise_company(p.company) or p.company.lower()
        employers[k] += 1
        display.setdefault(k, p.company)
    recency = {"7d": 0, "14d": 0, "30d": 0}
    for p in demand:
        age = (now - p.created).days
        for label, limit in (("7d", 7), ("14d", 14), ("30d", 30)):
            if age <= limit:
                recency[label] += 1

    sal = salary_stats(core, currency, source_currency)
    fetched = len(postings) + duplicates_merged
    total = max(sum(counts.values()), len(demand))  # the API's own total; never below what we actually saw
    top5 = sum(c for _, c in employers.most_common(5)) / len(demand) if demand else 0.0
    verdict, score, oconf, drivers, n_sig = outlook(
        len(core), len(demand), len(employers), total, scope, capped,
        (duplicates_merged if reposts_merged is None else reposts_merged) / max(fetched, 1), len(demand) / max(len(employers), 1), top5,
    )
    return MarketStats(
        counts=counts,
        fetched=fetched,
        duplicates_merged=duplicates_merged,
        core=len(core),
        sibling=len(sibling),
        excluded=len(excluded),
        capped=capped,
        distinct_employers=len(employers),
        top_employers=[(display[k], c) for k, c in employers.most_common(5)],
        recency=recency,
        salary=sal,
        skills=skill_stats(batches, len(core)),
        postings_stating_skills=len({i.posting_id for b in batches for i in b.items if i.skills}),
        volume_confidence=volume_confidence(len(core)),
        outlook=verdict,  # type: ignore[arg-type]
        outlook_score=round(score, 3),
        outlook_confidence=oconf,
        outlook_drivers=drivers,
        outlook_signals=n_sig,
        total_matches=total,
        scope=scope,  # type: ignore[arg-type]
    )
