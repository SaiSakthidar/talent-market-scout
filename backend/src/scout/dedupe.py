"""Dedupe postings: same id across variants, and reposts (same ad, new id)."""
from __future__ import annotations

import re
from collections import defaultdict
from difflib import SequenceMatcher

from .schemas import Posting

_SUFFIX = re.compile(
    r"\b(pvt|private|ltd|limited|inc|incorporated|llc|llp|corp|corporation|co|gmbh|plc)\b"
)
_NON = re.compile(r"[^a-z0-9 ]+")
SIMILARITY = 0.90


def normalise_company(s: str) -> str:
    s = _NON.sub(" ", s.lower())
    s = _SUFFIX.sub(" ", s)
    return " ".join(s.split())


def normalise_title(s: str) -> str:
    return " ".join(_NON.sub(" ", s.lower()).split())


def _city(p: Posting) -> tuple[str, ...]:
    """(country, state, city) from the job board's area, else the normalised location text."""
    return tuple(a.lower() for a in p.area[:3]) if len(p.area) >= 3 else (normalise_title(p.location),)


def _has_real_salary(p: Posting) -> bool:
    return p.salary_min is not None and not p.salary_predicted


def merge(a: Posting, b: Posting) -> Posting:
    """Merge b into a, keeping the best of both copies."""
    best = a if _has_real_salary(a) else b if _has_real_salary(b) else (a if a.salary_min is not None else b)
    ids = list(a.merged_ids)
    for i in [b.id, *b.merged_ids]:
        if i != a.id and i not in ids:
            ids.append(i)
    return a.model_copy(
        update={
            "salary_min": best.salary_min,
            "salary_max": best.salary_max,
            "salary_predicted": best.salary_predicted,
            "created": min(a.created, b.created),
            "location": a.location if len(a.location) >= len(b.location) else b.location,
            "merged_ids": ids,
        }
    )


def dedupe(postings: list[Posting]) -> tuple[list[Posting], int]:
    """Return (unique postings in first-seen order, number of duplicates merged)."""
    unique, same_id, reposts = dedupe_detail(postings)
    return unique, same_id + reposts


def dedupe_detail(postings: list[Posting]) -> tuple[list[Posting], int, int]:
    """Return (unique postings, same-id merges, repost merges).

    same-id: one ad returned by two of our title searches (search overlap, says nothing about the market).
    repost: the same ad published again under a new id (a heavy-hiring signal)."""
    merged = 0
    by_id: dict[str, Posting] = {}
    order: list[str] = []
    for p in postings:
        if p.id in by_id:
            by_id[p.id] = merge(by_id[p.id], p)
            merged += 1
        else:
            by_id[p.id] = p
            order.append(p.id)
    same_id = merged

    groups: dict[tuple[str, str], list[str]] = defaultdict(list)
    for pid in order:
        p = by_id[pid]
        groups[(normalise_company(p.company), normalise_title(p.title))].append(pid)

    drop: set[str] = set()
    for ids in groups.values():
        kept: list[str] = []
        for pid in ids:
            target = next(
                (
                    k
                    for k in kept
                    if _city(by_id[k]) == _city(by_id[pid])  # same requisition in another city is another opening
                    and SequenceMatcher(None, by_id[k].description, by_id[pid].description).ratio() >= SIMILARITY
                ),
                None,
            )
            if target is None:
                kept.append(pid)
            else:
                by_id[target] = merge(by_id[target], by_id[pid])
                drop.add(pid)
                merged += 1
    return [by_id[i] for i in order if i not in drop], same_id, merged - same_id
