"""Grounding: every number in LLM-written text must come from the computed facts."""
from __future__ import annotations

import re

from .schemas import BriefDraft, HiringRequest, MarketStats

_NUM = re.compile(r"\d[\d,]*\.?\d*")
SYMBOL = {"INR": "₹", "USD": "$", "GBP": "£", "EUR": "€", "CAD": "C$", "AUD": "A$"}


def fmt_money(value: float, currency: str) -> str:
    sym = SYMBOL.get(currency, currency + " ")
    if currency == "INR":
        x = value / 100_000
        return f"{sym}{x:.1f}".rstrip("0").rstrip(".") + "L"
    return f"{sym}{round(value / 1000)}k"


def fmt_pct(x: float) -> str:
    return f"{round(x * 100)}%"


_TOKEN = re.compile(r"(\d[\d,]*\.?\d*)\s*(%|days?\b)?", re.I)
_WINDOWS_KEY = "recency_windows_days"


def _tokens(text: str) -> list[tuple[float, str]]:
    out = []
    for num, unit in _TOKEN.findall(text or ""):
        try:
            out.append((float(num.replace(",", "").rstrip(".")), "%" if unit == "%" else "day" if unit else ""))
        except ValueError:
            pass
    return out


def numbers_in(text: str) -> set[float]:
    return {n for n, _ in _tokens(text)}


def facts_from_stats(
    stats: MarketStats, request: HiringRequest, window_days: int = 30, where: str | None = None,
    role: str | None = None,
) -> list[str]:
    s = stats.salary
    f = [
        f"role={role or request.role}",
        f"location={where or request.region or request.country.upper()}",
        f"window_days={window_days}",
        "recency_windows_days=7, 14, 30",
        "salary_band_definition=middle 50% of disclosed pay",
        f"fetched_postings={stats.fetched}",
        f"duplicates_merged={stats.duplicates_merged}",
        f"core_postings={stats.core}",
        f"adjacent_postings={stats.sibling}",
        f"excluded_postings={stats.excluded}",
        f"demand_postings={stats.core + stats.sibling}",
        f"distinct_employers={stats.distinct_employers}",
        f"volume_confidence={stats.volume_confidence}",
        f"hiring_outlook={stats.outlook}",
        f"total_matches={stats.total_matches}",
        f"outlook_confidence={stats.outlook_confidence}",
        f"postings_stating_skills={stats.postings_stating_skills}",
        f"pay_disclosed_postings={s.n_disclosed}",
        f"pay_disclosure_rate={fmt_pct(s.disclosure_rate)}",
        f"salary_basis={s.basis}",
    ]
    if stats.capped:
        f.append("recency_note=only the newest postings were fetched, so recency is not representative; do not discuss it")
    else:
        f += [f"posted_last_7_days={stats.recency['7d']}", f"posted_last_14_days={stats.recency['14d']}",
              f"posted_last_30_days={stats.recency['30d']}"]
    f += [f"adzuna_matches[{k}]={v}" for k, v in stats.counts.items()]
    if stats.capped:
        f.append("fetch_was_capped=true")
    if s.top_employer_share >= 0.25:
        f.append(f"pay_concentration={s.top_employer} accounts for {fmt_pct(s.top_employer_share)} of disclosed salaries")
    f.append("top_employers=" + ", ".join(f"{n} ({c})" for n, c in stats.top_employers))
    if s.basis == "postings" and s.median is not None:
        f += [f"salary_median={fmt_money(s.median, s.currency)}",
              f"salary_p25={fmt_money(s.p25, s.currency)}", f"salary_p75={fmt_money(s.p75, s.currency)}"]
    if s.raw_ranges and s.basis != "postings":
        f.append("disclosed_ranges=" + ", ".join(
            f"{fmt_money(a, s.currency)}-{fmt_money(b, s.currency)}" for a, b in s.raw_ranges))
    if s.estimate:
        f.append(f"salary_estimate_model_knowledge={fmt_money(s.estimate.low, s.currency)}-{fmt_money(s.estimate.high, s.currency)}")
    f += [f"skill[{k.name}]={k.count} postings ({fmt_pct(k.share)})" for k in stats.skills]
    return f


def ungrounded(draft: BriefDraft, facts: list[str]) -> list[str]:
    """Numbers in the draft's prose that FACTS do not support, unit-aware (sorted strings).

    Only the value after '=' counts (digits in key names such as salary_p25 never ground anything);
    a number followed by % must match a fact percentage; one followed by 'day(s)' must match a window.
    """
    any_n: set[float] = set()
    pct: set[float] = set()
    days: set[float] = set()
    for line in facts:
        key, _, val = line.partition("=")
        if key == _WINDOWS_KEY:
            days |= numbers_in(val)
            continue
        for n, unit in _tokens(val):
            any_n.add(n)
            if unit == "%":
                pct.add(n)
            if key == "window_days":
                days.add(n)
    prose = [draft.summary, draft.outlook_reason, draft.market_context or "", draft.recommended_title]
    prose += [i.statement for i in draft.insights]
    bad: set[float] = set()
    for t in prose:
        for n, unit in _tokens(t):
            ok = n in pct if unit == "%" else n in days if unit == "day" else n in any_n
            if not ok:
                bad.add(n)
    return sorted(f"{n:g}" for n in bad)
