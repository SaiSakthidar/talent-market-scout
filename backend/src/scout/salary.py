"""Salary normalisation (period, currency) and the disclosure tiers."""
from __future__ import annotations

import statistics
from collections import Counter
from typing import Literal

from .dedupe import normalise_company
from .schemas import Posting, SalaryEstimate, SalaryStats

# (hourly_below, monthly_below) heuristics by currency magnitude
_THRESHOLDS = {"INR": (1_000, 100_000)}
_DEFAULT_THRESHOLDS = (200, 15_000)
# Approximate static rates to USD (dated 2026-12-13); used only when the user asks for a
# currency different from the market's own. Shown as an assumption in run notes.
FX_TO_USD = {"USD": 1.0, "INR": 0.0115, "GBP": 1.27, "EUR": 1.08, "CAD": 0.73, "AUD": 0.65}
MIN_FOR_STATS = 8


def annualise(value: float, currency: str) -> tuple[float, Literal["annual", "monthly", "hourly"]]:
    hourly_below, monthly_below = _THRESHOLDS.get(currency, _DEFAULT_THRESHOLDS)
    if value < hourly_below:
        return value * 2080, "hourly"
    if value < monthly_below:
        return value * 12, "monthly"
    return value, "annual"


def convert(value: float, src: str, dst: str) -> float:
    if src == dst or src not in FX_TO_USD or dst not in FX_TO_USD:
        return value
    return value * FX_TO_USD[src] / FX_TO_USD[dst]


def posting_range(p: Posting, currency: str) -> tuple[float, float] | None:
    """Annualised (min, max) for an employer-disclosed salary, else None."""
    if p.salary_predicted or (p.salary_min is None and p.salary_max is None):
        return None
    lo = p.salary_min if p.salary_min is not None else p.salary_max
    hi = p.salary_max if p.salary_max is not None else p.salary_min
    return annualise(lo, currency)[0], annualise(hi, currency)[0]


def posting_midpoint(p: Posting, currency: str) -> float | None:
    r = posting_range(p, currency)
    return None if r is None else (r[0] + r[1]) / 2


def salary_stats(core: list[Posting], currency: str, source_currency: str | None = None) -> SalaryStats:
    src = source_currency or currency
    ranges: list[tuple[float, float]] = []
    payers: list[str] = []
    for p in core:
        r = posting_range(p, src)
        if r:
            ranges.append((convert(r[0], src, currency), convert(r[1], src, currency)))
            payers.append(p.company)
    top, top_share = None, 0.0
    if len(payers) >= MIN_FOR_STATS:  # a share of 1 or 2 salaries is meaningless
        names = Counter(normalise_company(c) or c.lower() for c in payers)
        key, cnt = names.most_common(1)[0]
        top, top_share = next(c for c in payers if (normalise_company(c) or c.lower()) == key), cnt / len(payers)
    n_core, n = len(core), len(ranges)
    rate = n / n_core if n_core else 0.0
    mids = [(a + b) / 2 for a, b in ranges]
    if n >= MIN_FOR_STATS:
        q = statistics.quantiles(mids, n=4, method="inclusive")
        return SalaryStats(
            n_core=n_core, n_disclosed=n, disclosure_rate=rate, median=statistics.median(mids),
            p25=q[0], p75=q[2], currency=currency, raw_ranges=ranges, basis="postings",
            top_employer=top, top_employer_share=top_share,
        )
    return SalaryStats(
        n_core=n_core, n_disclosed=n, disclosure_rate=rate, currency=currency, raw_ranges=ranges,
        basis="model_estimate_anchored" if n else "model_estimate",
        top_employer=top, top_employer_share=top_share,
    )


def check_estimate(
    est: SalaryEstimate, anchors: list[tuple[float, float]]
) -> tuple[SalaryEstimate, list[str]]:
    """Sanity-check an LLM salary estimate against disclosed anchors; return (fixed, notes)."""
    notes: list[str] = []
    low, high = sorted((est.low, est.high))
    if low <= 0:
        low = max(high * 0.5, 1.0)
        notes.append("salary estimate had a non-positive low end; adjusted")
    for a_lo, a_hi in anchors:
        mid = (a_lo + a_hi) / 2
        if mid < low * 0.7 or mid > high * 1.3:
            low, high = min(low, a_lo), max(high, a_hi)
            notes.append("salary estimate widened to include disclosed postings")
            break
    if low > 0 and high / low > 4:
        notes.append("salary estimate range is very wide; treat as indicative only")
    step = 100_000 if est.currency == "INR" else 5_000
    low, high = round(low / step) * step, round(high / step) * step
    if high <= low:
        high = low + step
    return est.model_copy(update={"low": float(low), "high": float(high)}), notes
