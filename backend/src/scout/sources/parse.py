"""Parse raw Adzuna search JSON into typed postings."""
from __future__ import annotations

import html
import re
from datetime import datetime, timezone

from ..schemas import Posting

_WS = re.compile(r"\s+")


def clean_text(s: str) -> str:
    """Unescape HTML entities, drop Adzuna's `&xa;` newline debris, collapse whitespace."""
    s = (s or "").replace("&xa;", " ")
    s = html.unescape(s)
    return _WS.sub(" ", s).strip()


def _num(v) -> float | None:
    try:
        return float(v) if v is not None and v != "" else None
    except (TypeError, ValueError):
        return None


def _created(v: str | None) -> datetime:
    try:
        dt = datetime.fromisoformat((v or "").replace("Z", "+00:00"))
        return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    except ValueError:
        return datetime.now(timezone.utc)


def parse_posting(r: dict, variant: str) -> Posting:
    loc = r.get("location") or {}
    return Posting(
        id=str(r.get("id", "")),
        title=clean_text(r.get("title", "")),
        company=clean_text((r.get("company") or {}).get("display_name") or "") or "Unknown",
        location=clean_text(loc.get("display_name", "")),
        area=[str(a) for a in (loc.get("area") or [])],
        created=_created(r.get("created")),
        description=clean_text(r.get("description", "")),
        salary_min=_num(r.get("salary_min")),
        salary_max=_num(r.get("salary_max")),
        salary_predicted=str(r.get("salary_is_predicted", "0")) == "1",
        contract_time=r.get("contract_time"),
        redirect_url=r.get("redirect_url", ""),
        category=(r.get("category") or {}).get("label"),
        variant=variant,
    )


def parse_page(raw: dict, variant: str) -> tuple[int, list[Posting]]:
    """Return (Adzuna total `count`, postings on this page). Skips unparseable rows."""
    postings: list[Posting] = []
    for r in raw.get("results") or []:
        try:
            p = parse_posting(r, variant)
        except Exception:  # malformed row: skip, never crash the run
            continue
        if p.id and p.title:
            postings.append(p)
    return int(raw.get("count") or 0), postings
