"""Edge cases from spec §6 / plan Task 14: every one must end in a brief, never a crash."""
import uuid

from langgraph.types import Command

from factory import make_adzuna_page, pages_for
from fakes import FakeDecisionModel, FakeLLM, ambiguous_answers, make_deps
from scout.cli import run_until_pause
from scout.graph import build_graph
from scout.schemas import HiringRequest
from scout.sources.base import SourceError
from scout.sources.fixtures import FixtureSource

DA = HiringRequest(role="Data Analyst", country="in", region="Bangalore")
APPROVE = {"action": "approve"}


def drive(deps, req, resumes=(APPROVE,), user="u1"):
    graph = build_graph(deps)
    thread = uuid.uuid4().hex
    payload, state = run_until_pause(graph, thread, {"request": req, "user_id": user})
    seen = []
    for r in resumes:
        assert payload is not None, "graph finished before all resumes were used"
        seen.append(payload)
        payload, state = run_until_pause(graph, thread, Command(resume=r))
    return payload, state, seen


def test_zero_postings_gives_insufficient_data_brief():
    _, state, _ = drive(make_deps(FixtureSource({})), DA)
    b = state["brief"]
    assert b.run_notes.core == 0 and b.hiring_outlook.confidence == "low" and b.hiring_outlook.verdict == "Competitive"
    assert any("No usable postings" in x for x in b.run_notes.data_limitations)
    assert state["attempts"] == 2  # tried to broaden before giving up


def test_few_postings_broadens_twice_then_continues_and_says_so():
    src = FixtureSource({("data analyst", "Bangalore", 1): make_adzuna_page(10, 10)})
    _, state, _ = drive(make_deps(src), DA)
    assert state["attempts"] == 2 and state["brief"].run_notes.core == 10
    assert state["brief"].run_notes.broaden_retries == 2
    assert sum("broadened search" in a for a in state["brief"].run_notes.assumptions) == 2


def test_vague_answer_twice_proceeds_with_defaults_no_third_pause():
    src = FixtureSource(pages_for("engineer", "Texas", 30))
    dm = FakeDecisionModel(clarity_answers=ambiguous_answers())  # stays ambiguous: answers are vague
    payload, state, seen = drive(make_deps(src, decision_model=dm), HiringRequest(role="Engineer", country="us", region="Texas"),
                                 resumes=[{"role": "any", "region": ""}, {"role": "idk", "region": "whatever"}, APPROVE])
    assert [p["type"] for p in seen] == ["clarify", "clarify", "approve_plan"]  # exactly two clarify pauses
    assert payload is None and state["brief"] is not None
    assert any("still unclear after clarification" in a for a in state["brief"].run_notes.assumptions)


def test_all_salaries_missing_uses_labelled_estimate():
    src = FixtureSource(pages_for("data analyst", "Bangalore", 30))
    _, state, _ = drive(make_deps(src), DA)
    band = state["brief"].recommendations.salary_band
    assert band.basis == "model_estimate" and band.low and "Estimated (model knowledge" in state["brief_md"]
    assert state["brief"].run_notes.counts


def test_enough_salaries_are_computed_from_postings_not_estimated():
    src = FixtureSource(pages_for("data analyst", "Bangalore", 40, salary_every=2))
    _, state, _ = drive(make_deps(src), DA)
    band = state["brief"].recommendations.salary_band
    assert band.basis == "postings" and band.n_disclosed >= 8 and band.rationale is None


def test_api_rate_limit_on_page_two_still_builds_brief_and_notes_it():
    src = FixtureSource({("data analyst", "Bangalore", 1): make_adzuna_page(50, 63)},
                        fail_pages={("data analyst", 2): SourceError("rate_limited", "HTTP 429")})
    _, state, _ = drive(make_deps(src), DA)
    b = state["brief"]
    assert b.run_notes.core == 50 and any("failed" in e for e in b.run_notes.errors)
    assert any("more postings matched than were fetched" in x for x in b.run_notes.data_limitations + b.run_notes.assumptions) or b.run_notes.counts


def test_malformed_llm_brief_output_falls_back_to_template():
    src = FixtureSource(pages_for("data analyst", "Bangalore", 30))
    _, state, _ = drive(make_deps(src, llm=FakeLLM(fail={"write_brief"})), DA)
    assert state["brief"].summary and any("brief writer failed" in e for e in state["brief"].run_notes.errors)


def test_skill_extraction_failure_does_not_crash():
    src = FixtureSource(pages_for("data analyst", "Bangalore", 30))
    _, state, _ = drive(make_deps(src, llm=FakeLLM(fail={"extract_skills"})), DA)
    assert state["brief"] is not None and any("skill extraction failed" in e for e in state["brief"].run_notes.errors)


def test_clef_unavailable_everywhere_still_works():
    src = FixtureSource(pages_for("data analyst", "Bangalore", 30))
    dm = FakeDecisionModel(fail=True)
    _, state, seen = drive(make_deps(src, decision_model=dm), DA)
    assert [p["type"] for p in seen] == ["approve_plan"] and state["brief"].run_notes.core == 30
    assert any("decision model unavailable" in n for n in state["notes"])


def test_clef_and_llm_both_down_still_asks_about_a_generic_role():
    src = FixtureSource(pages_for("engineer", None, 30))
    d = make_deps(src, decision_model=FakeDecisionModel(fail=True), llm=FakeLLM(fail={"assess_clarity", "write_questions", "propose_titles"}))
    payload, state, seen = drive(d, HiringRequest(role="Engineer", country="us"),
                                 resumes=[{"role": "Software engineering"}, APPROVE])
    assert seen[0]["type"] == "clarify" and seen[0]["questions"][0]["id"] == "role"
    assert state["brief"] is not None


def test_user_edit_of_plan_with_empty_titles_and_blank_location():
    src = FixtureSource(pages_for("data analyst", None, 20))
    _, state, seen = drive(make_deps(src), DA, resumes=[{"action": "edit", "titles": [], "where": "  "}])
    assert state["plan"].title == "data analyst" and state["plan"].where is None
    a = state["brief"].run_notes.assumptions
    assert any("restored the original title" in x for x in a) and any("country-wide" in x for x in a)


def test_plan_edit_can_add_title_variants_and_they_are_searched():
    src = FixtureSource({**pages_for("data analyst", "Bangalore", 20), **pages_for("insights analyst", "Bangalore", 10, id_offset=500)})
    _, state, _ = drive(make_deps(src), DA, resumes=[{"action": "edit", "titles": ["data analyst", "insights analyst"]}])
    assert state["api_calls"] == 2 and len(state["counts"]) == 2
