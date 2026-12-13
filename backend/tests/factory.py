"""Test data: Adzuna-shaped pages and deterministic fakes helpers."""
from __future__ import annotations

import random
from datetime import datetime, timedelta, timezone

_WORDS = ("alpha bravo charlie delta echo foxtrot golf hotel india juliet kilo lima mike november oscar "
          "papa quebec romeo sierra tango uniform victor whiskey xray yankee zulu report model query "
          "dashboard stakeholder pipeline forecast insight metric cohort funnel schema warehouse "
          "ledger audit roadmap sprint backlog vendor contract policy invoice").split()
COMPANIES = [f"Company{i} Pvt Ltd" for i in range(60)]


def _desc(i: int, title: str) -> str:
    body = " ".join(random.Random(i).choices(_WORDS, k=45))
    return f"We are hiring a {title} (req {i}). {body} Skills: SQL, Excel, Python."


def make_result(i: int, title: str, company: str | None = None, salary: tuple[float, float] | None = None,
                predicted: bool = False, days_ago: int = 1, description: str | None = None) -> dict:
    created = datetime.now(timezone.utc) - timedelta(days=days_ago)
    r = {
        "id": str(1000 + i), "title": title,
        "description": description if description is not None else _desc(i, title),
        "company": {"display_name": company or COMPANIES[i % len(COMPANIES)]},
        "location": {"display_name": "Bangalore, Karnataka", "area": ["India", "Karnataka", "Bangalore"]},
        "created": created.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "salary_is_predicted": "1" if predicted else "0",
        "redirect_url": f"https://example.test/{1000 + i}", "category": {"label": "IT Jobs", "tag": "it-jobs"},
        "contract_time": "full_time" if i % 2 == 0 else None,
    }
    if salary:
        r["salary_min"], r["salary_max"] = salary
    return r


def make_adzuna_page(n: int, count: int, *, title: str = "Data Analyst", salary_every: int = 0,
                     start_id: int = 1, salary: tuple[float, float] = (1_000_000, 1_400_000),
                     title_fn=None) -> dict:
    results = []
    for k in range(n):
        i = start_id + k
        t = title_fn(i) if title_fn else title
        sal = salary if salary_every and i % salary_every == 0 else None
        results.append(make_result(i, t, salary=sal, days_ago=i % 20))
    return {"__CLASS__": "Adzuna::API::Response::JobSearchResults", "count": count, "mean": 0, "results": results}


def pages_for(title: str, where: str | None, total: int, id_offset: int = 0, **kw) -> dict:
    """All pages (50 each) for one (title, where) query, as FixtureSource input."""
    out, start = {}, 1 + id_offset
    for page in range(1, (total + 49) // 50 + 1):
        n = min(50, total - (page - 1) * 50)
        out[(title, where, page)] = make_adzuna_page(n, total, title=title, start_id=start, **kw)
        start += n
    return out


def make_posting(i: int, title: str = "Data Analyst", family: str = "core", company: str | None = None,
                 salary: tuple[float, float] | None = None, predicted: bool = False, days_ago: int = 1,
                 description: str | None = None):
    from scout.sources.parse import parse_posting

    p = parse_posting(make_result(i, title, company, salary, predicted, days_ago, description), "data analyst")
    return p.model_copy(update={"family": family})
