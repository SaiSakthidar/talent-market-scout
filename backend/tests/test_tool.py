import json

from factory import make_adzuna_page
from scout.sources.base import SourceError
from scout.sources.fixtures import FixtureSource
from scout.tools import make_search_tool


def call(tool, **args):
    return tool.invoke({"name": "search_jobs", "args": args, "id": "c1", "type": "tool_call"})


def test_tool_returns_compact_content_and_full_artifact():
    src = FixtureSource({("data analyst", "bangalore", 1): make_adzuna_page(50, 63)})
    msg = call(make_search_tool(src), title="data analyst", where="bangalore", country="in", page=1)
    c = json.loads(msg.content)
    assert c["count"] == 63 and c["returned"] == 50 and len(c["sample_titles"]) == 5
    assert msg.artifact["key"] == "data analyst @ bangalore / 30d" and len(msg.artifact["raw"]["results"]) == 50


def test_tool_turns_source_error_into_content():
    src = FixtureSource({}, fail_pages={("data analyst", 1): SourceError("rate_limited", "slow down")})
    msg = call(make_search_tool(src), title="data analyst", where="x", country="in")
    assert json.loads(msg.content)["error"] == "rate_limited" and msg.artifact is None


def test_tool_reports_short_page_so_agent_stops():
    src = FixtureSource({("data analyst", "x", 2): make_adzuna_page(13, 63)})
    c = json.loads(call(make_search_tool(src), title="data analyst", where="x", country="in", page=2).content)
    assert c["returned"] == 13 < 50
