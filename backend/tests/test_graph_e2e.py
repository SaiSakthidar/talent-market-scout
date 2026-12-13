"""End-to-end graph runs on fakes: pauses, resume on the same thread, batching, Store prefs."""
from __future__ import annotations

import uuid

from langgraph.types import Command

from factory import pages_for
from fakes import FakeDecisionModel, FakeLLM, ambiguous_answers, make_deps
from scout.cli import run_until_pause
from scout.graph import build_graph
from scout.schemas import HiringRequest
from scout.sources.fixtures import FixtureSource


def run(graph, req, user="u1", resumes=(), thread=None):
    thread = thread or uuid.uuid4().hex
    payload, state = run_until_pause(graph, thread, {"request": req, "user_id": user})
    seen = []
    for r in resumes:
        assert payload is not None, "expected a pause"
        seen.append(payload)
        payload, state = run_until_pause(graph, thread, Command(resume=r))
    return payload, state, seen, thread


def test_clear_request_runs_straight_through():
    src = FixtureSource(pages_for("data analyst", "Bangalore", 63, salary_every=7))
    graph = build_graph(make_deps(src))
    req = HiringRequest(role="Data Analyst", country="in", region="Bangalore")
    payload, state = run_until_pause(graph, "t1", {"request": req, "user_id": "u1"})
    assert payload["type"] == "approve_plan"  # only the plan pause, no clarify pause
    payload, state = run_until_pause(graph, "t1", Command(resume={"action": "approve"}))
    assert payload is None and state["brief"] is not None
    assert state["api_calls"] == 2  # 63 postings = 2 pages of one title
    assert state["brief"].run_notes.core == 63
    assert not state["qa_log"]


def test_ambiguous_request_pauses_and_resumes_same_thread():
    src = FixtureSource(pages_for("software engineer", "Austin", 40))
    dm = FakeDecisionModel(clarity_answers=lambda st: ambiguous_answers() if "field:" not in st["requested_role"] else None)
    graph = build_graph(make_deps(src, decision_model=dm))
    req = HiringRequest(role="Engineer", country="us", region="Texas")
    payload, state, seen, _ = run(graph, req, resumes=[
        {"role": "Software engineering", "region": "Austin"},
        {"action": "approve"},
    ])
    assert seen[0]["type"] == "clarify" and 1 <= len(seen[0]["questions"]) <= 3
    assert {q["id"] for q in seen[0]["questions"]} == {"role", "region"}
    assert seen[1]["type"] == "approve_plan"
    assert payload is None and state["brief"] is not None
    assert len(state["qa_log"]) == 2
    assert state["plan"].where == "Austin"


def test_large_market_batches_in_parallel_and_notes_cap():
    src = FixtureSource(pages_for("data analyst", "Bangalore", 740))
    graph = build_graph(make_deps(src))
    req = HiringRequest(role="Data Analyst", country="in", region="Bangalore")
    _, state, _, _ = run(graph, req, resumes=[{"action": "approve"}])
    assert state["api_calls"] == 6  # page cap
    assert len(state["batch_results"]) == 6  # 300 core postings / 50
    assert state["brief"].run_notes.fetched == 300
    assert any("more postings matched than were fetched" in n for n in state["notes"])


def test_store_prefills_currency_on_second_run():
    src = FixtureSource(pages_for("data analyst", "Bangalore", 30))
    deps = make_deps(src)
    graph = build_graph(deps)
    first = HiringRequest(role="Data Analyst", country="in", region="Bangalore", currency="USD")
    run(graph, first, user="u1", resumes=[{"action": "approve"}])
    second = HiringRequest(role="Data Analyst", country="in", region="Bangalore")
    _, state, _, _ = run(graph, second, user="u1", resumes=[{"action": "approve"}])
    assert state["request"].currency == "USD"
    assert any("currency from preferences: USD" in n for n in state["notes"])
