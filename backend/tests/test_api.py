"""HTTP/SSE API tests on fakes: streaming, both pauses, resume on the same thread, validation."""
import json

import pytest
from fastapi.testclient import TestClient

import scout.api as api
from factory import pages_for
from fakes import FakeDecisionModel, ambiguous_answers, make_deps
from scout.sources.fixtures import FixtureSource


def events(resp) -> list[tuple[str, dict]]:
    out = []
    for block in resp.text.strip().split("\n\n"):
        lines = dict(l.split(": ", 1) for l in block.splitlines() if ": " in l)
        out.append((lines["event"], json.loads(lines["data"])))
    return out


@pytest.fixture
def client():
    api._Runtime.graph = None
    api._Runtime.deps = make_deps(FixtureSource(pages_for("data analyst", "Bangalore", 30)))
    yield TestClient(api.app)
    api._Runtime.graph = None
    api._Runtime.deps = None


BODY = {"request": {"role": "Data Analyst", "country": "in", "region": "Bangalore"}, "user_id": "t"}


def test_health_and_config(client):
    assert client.get("/api/health").json()["status"] == "ok"
    cfg = client.get("/api/config").json()
    assert {c["code"] for c in cfg["countries"]} == {"in", "us", "gb", "au", "ca", "de"} and cfg["limits"]["page_cap"] == 6


def test_run_streams_phases_then_pauses_for_plan_approval_then_finishes(client):
    ev = events(client.post("/api/runs", json=BODY))
    kinds = [e for e, _ in ev]
    assert kinds[0] == "run" and kinds[-1] == "interrupt" and "node" in kinds
    thread = ev[0][1]["thread_id"]
    nodes = [d["node"] for e, d in ev if e == "node"]
    assert nodes[:3] == ["intake", "assess_clarity", "plan_search"]
    pause = ev[-1][1]
    assert pause["type"] == "approve_plan" and pause["plan"]["title"] == "data analyst"

    ev2 = events(client.post(f"/api/runs/{thread}/resume", json={"payload": {"action": "approve"}}))
    assert ev2[-1][0] == "done"
    done = ev2[-1][1]
    assert done["brief"]["role"] == "Data Analyst" and "# Talent Market Brief" in done["markdown"]
    assert done["stats"]["core"] == 30 and done["stats"]["skills"]  # the UI draws its charts from stats
    tools = [d["summary"] for e, d in ev2 if e == "node" and d["node"] == "tools"]
    assert tools and tools[0]["results"][0]["count"] == 30


def test_ambiguous_request_streams_a_clarify_interrupt(client):
    api._Runtime.graph = None
    api._Runtime.deps = make_deps(FixtureSource({}), decision_model=FakeDecisionModel(ambiguous_answers()))
    ev = events(client.post("/api/runs", json={"request": {"role": "Engineer", "country": "us", "region": "Texas"}}))
    assert ev[-1][0] == "interrupt" and ev[-1][1]["type"] == "clarify"
    assert {q["id"] for q in ev[-1][1]["questions"]} == {"role", "region"}
    clarity = next(d for e, d in ev if e == "node" and d["node"] == "assess_clarity")["summary"]
    assert clarity["decision"] == "unclear" and clarity["role_top_p"] < 0.5


def test_resume_unknown_thread_is_404(client):
    assert client.post("/api/runs/nope/resume", json={"payload": {"action": "approve"}}).status_code == 404


def test_blank_or_oversized_input_is_rejected(client):
    assert client.post("/api/runs", json={"request": {"role": "   ", "country": "in"}}).status_code == 422
    assert client.post("/api/runs", json={"request": {"role": "x" * 200, "country": "in"}}).status_code == 422
    assert client.post("/api/runs", json={"request": {"role": "Nurse", "country": "zz"}}).status_code == 422


def test_samples_endpoint_lists_the_briefs_in_the_samples_folder(client, tmp_path, monkeypatch):
    (tmp_path / "demo-run").mkdir()
    (tmp_path / "demo-run" / "brief.json").write_text('{"role": "Data Analyst"}')
    (tmp_path / "demo-run" / "brief.md").write_text("# Brief")
    (tmp_path / "not-a-run").mkdir()  # folders without a brief are ignored
    monkeypatch.setattr(api, "SAMPLES_DIR", tmp_path)
    api._samples.cache_clear()
    try:
        got = client.get("/api/samples").json()
        assert [x["id"] for x in got] == ["demo-run"] and got[0]["markdown"] == "# Brief"
        monkeypatch.setattr(api, "SAMPLES_DIR", tmp_path / "missing")
        api._samples.cache_clear()
        assert client.get("/api/samples").json() == []  # no samples folder is fine
    finally:
        api._samples.cache_clear()
