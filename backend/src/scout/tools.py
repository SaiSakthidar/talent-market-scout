"""The jobs API exposed to the model as a LangChain tool."""
from __future__ import annotations

import json

from langchain_core.tools import BaseTool, tool

from .sources.base import JobSource, SourceError


def make_search_tool(source: JobSource) -> BaseTool:
    @tool(response_format="content_and_artifact")
    def search_jobs(
        title: str, where: str | None = None, country: str = "us", page: int = 1, max_days_old: int = 30
    ):
        """Search live job postings whose TITLE contains all words of `title` (any order),
        in one location, newest first.
        Returns the total match `count` and up to 50 postings for this `page`.
        Each call spends 1 unit of a small budget: fetch another page only while
        count > page * 50, and do not repeat a query you already made.
        Args: title (e.g. 'data analyst'); where (city/region or null for country-wide);
        country (2-letter code); page (1-based); max_days_old (recency window)."""
        try:
            raw = source.search(
                title=title, country=country, where=where, page=page, max_days_old=max_days_old
            )
        except SourceError as e:
            return json.dumps({"error": e.kind, "message": e.message, "title": title, "page": page}), None
        results = raw.get("results") or []
        content = {
            "title": title,
            "page": page,
            "count": raw.get("count", 0),
            "returned": len(results),
            "sample_titles": [r.get("title", "") for r in results[:5]],
        }
        key = f"{title} @ {where or country} / {max_days_old}d"
        return json.dumps(content), {"variant": title, "key": key, "page": page, "raw": raw}

    return search_jobs
