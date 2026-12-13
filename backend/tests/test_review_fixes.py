"""Regression tests for the final whole-branch review (each written RED before its fix)."""
import uuid
from datetime import datetime, timezone

from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langgraph.store.memory import InMemoryStore
from langgraph.types import Command

from factory import make_posting, pages_for
from fakes import FakeDecisionModel, FakeLLM, ambiguous_answers, make_deps, make_settings
from scout.clarity import classify_family
from scout.cli import run_until_pause
from scout.graph import build_graph
from scout.grounding import facts_from_stats, ungrounded
from scout.nodes.gather import make_search_agent
from scout.nodes.report import make_write_brief
from scout.nodes.understand import make_assess_clarity
from scout.schemas import BriefDraft, ClarifyingQuestion, DraftInsight, HiringRequest, SalaryEstimate, SearchPlan
from scout.sources.fixtures import FixtureSource
from scout.stats import aggregate

APPROVE = {"action": "approve"}


def _run(graph, req, user, resumes=(APPROVE,)):
    t = uuid.uuid4().hex
    payload, state = run_until_pause(graph, t, {"request": req, "user_id": user})
    for r in resumes:
        payload, state = run_until_pause(graph, t, Command(resume=r))
    return state


# I1 ─ a currency defaulted from one country must not become the next country's preference
def test_defaulted_currency_is_not_saved_as_a_preference():
    src = FixtureSource({**pages_for("data analyst", "Bangalore", 30), **pages_for("data analyst", "Austin", 30, id_offset=900)})
    graph = build_graph(make_deps(src))
    first = _run(graph, HiringRequest(role="Data Analyst", country="in", region="Bangalore"), "u1")
    assert first["request"].currency == "INR"
    second = _run(graph, HiringRequest(role="Data Analyst", country="us", region="Austin"), "u1")
    assert second["request"].currency == "USD"


# I2 ─ LLM-chosen question ids must not matter
class _OddIdsLLM(FakeLLM):
    def write_questions(self, request, role_options, reasons):
        return [ClarifyingQuestion(id="q1", field="role", text="Which?", options=role_options),
                ClarifyingQuestion(id="q2", field="region", text="Where?", options=["Whole Texas", "Austin"])]


def test_question_ids_are_normalised_to_their_field():
    d = make_deps(FixtureSource({}), llm=_OddIdsLLM(), decision_model=FakeDecisionModel(ambiguous_answers()))
    out = make_assess_clarity(d)({"request": HiringRequest(role="Engineer", country="us", region="Texas"), "qa_log": []})
    assert [q.id for q in out["clarity"].questions] == ["role", "region"]


# I3 ─ digits inside fact KEY names must not whitelist numbers
def _stats_state(n=3, **kw):
    ps = [make_posting(i, company=f"C{i}") for i in range(n)]
    st = aggregate(ps, [], {"data analyst @ Bangalore / 30d": n}, 0, False, "INR", datetime.now(timezone.utc), "INR")
    req = HiringRequest(role="Data Analyst", country="in", region="Bangalore", currency="INR")
    plan = SearchPlan(title="data analyst", variants=[], country="in", where="Bangalore", page_cap=6, est_calls=1, **kw)
    return {"request": req, "postings": ps, "stats": st, "plan": plan, "qa_log": [], "notes": [], "user_id": "u", "api_calls": 1, "attempts": 0}


def _draft(text, outlook="x"):
    return BriefDraft(summary=text, insights=[DraftInsight(statement=text, category="demand", fact_keys=[])],
                      recommended_title="Data Analyst", lead_skills=[], outlook_reason=outlook)


def test_numbers_from_fact_key_names_are_not_grounded():
    s = _stats_state()
    facts = facts_from_stats(s["stats"], s["request"])
    bad = ungrounded(_draft("75% of postings require SQL; demand rose 14% and 25 firms hire."), facts)
    assert {"75", "14", "25"} <= set(bad)
    assert ungrounded(_draft("3 postings, some posted in the last 14 days, within a 30 day window."), facts) == []


# I4 ─ brief location and window follow the plan actually searched
def test_brief_location_and_window_follow_the_final_plan():
    s = _stats_state(max_days_old=60)
    s["plan"] = s["plan"].model_copy(update={"where": "Karnataka"})  # broaden widened the city
    out = make_write_brief(make_deps(FixtureSource({}), llm=FakeLLM(fail={"write_brief"})))(s, store=InMemoryStore())
    assert out["brief"].location == "Karnataka"
    assert "Karnataka" in out["brief"].summary and "60 days" in out["brief"].summary and "30 days" not in out["brief"].summary
    assert "location=Karnataka" in facts_from_stats(s["stats"], s["request"], 60, "Karnataka")


# I5 ─ the code (not just the prompt) stops repeats, pages past the end, and pins the country
class _Scripted:
    def __init__(self, calls):
        self.calls = calls

    def invoke(self, _):
        return AIMessage(content="", tool_calls=[{"name": "search_jobs", "id": f"n{i}", "args": a} for i, a in enumerate(self.calls)])


def _history_state():
    q = {"title": "data analyst", "where": "Bangalore", "country": "in", "page": 1, "max_days_old": 30}
    return {"attempts": 0, "plan": SearchPlan(title="data analyst", variants=[], country="in", where="Bangalore", page_cap=6, est_calls=1),
            "messages": [HumanMessage(content="PLAN"), AIMessage(content="", tool_calls=[{"name": "search_jobs", "id": "h1", "args": q}]),
                         ToolMessage(content='{"title":"data analyst","page":1,"count":20,"returned":20}', tool_call_id="h1")]}


def test_search_agent_drops_repeated_and_past_the_end_calls_and_pins_country():
    base = {"title": "data analyst", "where": "Bangalore", "country": "us", "max_days_old": 30}
    d = make_deps(FixtureSource({}))
    d.search_llm = _Scripted([{**base, "page": 1}, {**base, "page": 2},  # repeat; page 2 after a short page
                              {**base, "title": "insights analyst", "page": 1}, {**base, "title": "insights analyst", "page": 1}])
    out = make_search_agent(d)(_history_state())
    calls = out["messages"][0].tool_calls
    assert [(c["args"]["title"], c["args"]["page"]) for c in calls] == [("insights analyst", 1)]
    assert calls[0]["args"]["country"] == "in" and any("redundant" in n for n in out["notes"])


# I6 ─ default must not be replay (recordings are gitignored on a fresh clone)
def test_default_jobs_mode_is_live():
    assert make_settings().JOBS_MODE == "live"


# M3 ─ without a decision model, approved synonym titles still count as core
def test_rule_fallback_accepts_any_approved_title():
    ps = [make_posting(1, "Insights Analyst Lead"), make_posting(2, "Data Governance Analyst")]
    out, _ = classify_family(None, "data analyst", ps, titles=["data analyst", "insights analyst"])
    assert [p.family for p in out] == ["core", "sibling"]


# M2 ─ a model salary rationale must not carry numbers that can contradict the band
def test_salary_rationale_digits_are_dropped():
    s = _stats_state(5)
    s["stats"].salary.estimate = SalaryEstimate(low=600_000, high=1_800_000, currency="INR", rationale="Typically ₹6-10L for juniors.")
    out = make_write_brief(make_deps(FixtureSource({})))(s, store=InMemoryStore())
    r = out["brief"].recommendations.salary_band.rationale
    assert r and not any(c.isdigit() for c in r)


# ── live-run findings: family filter must trust an exact title match; skills coverage must be visible
def test_exact_title_match_is_core_even_if_the_decision_model_disagrees():
    ps = [make_posting(1, "Sr. Data Analyst"), make_posting(2, "Analytics Associate"), make_posting(3, "Data Analyst II")]
    dm = FakeDecisionModel(family_fn=lambda title: "sibling")  # a noisy decision model
    out, _ = classify_family(dm, "data analyst", ps)
    assert [p.family for p in out] == ["core", "sibling", "core"]
    asked = [q["instructions"] for _, qs in dm.calls for q in qs.values()]
    assert len(asked) == 1 and "Analytics Associate" in asked[0]  # only the fuzzy one reaches Clef
    assert "Snippet" not in asked[0]  # title only: description boilerplate must not drive the label


def test_stats_and_facts_expose_skill_coverage():
    from scout.schemas import BatchSkills, PostingSkills

    ps = [make_posting(i, company=f"C{i}") for i in range(4)]
    batches = [BatchSkills(batch_id=0, items=[PostingSkills(posting_id=ps[0].id, skills=["SQL"]),
                                              PostingSkills(posting_id=ps[1].id, skills=[]),
                                              PostingSkills(posting_id=ps[2].id, skills=["Excel"])])]
    st = aggregate(ps, batches, {}, 0, False, "INR", datetime.now(timezone.utc), "INR")
    assert st.postings_stating_skills == 2
    facts = facts_from_stats(st, HiringRequest(role="Data Analyst", country="in"))
    assert "postings_stating_skills=2" in facts


# ── sample-2 findings: role label, employer concentration, capped recency, range clutter
def _brief_for(state_over=None, llm=None):
    s = _stats_state(40)
    s.update(state_over or {})
    return make_write_brief(make_deps(FixtureSource({}), llm=llm or FakeLLM()))(s, store=InMemoryStore())


def test_brief_names_the_role_actually_searched():
    s = _stats_state(5)
    s["plan"] = s["plan"].model_copy(update={"title": "software engineer"})
    out = make_write_brief(make_deps(FixtureSource({})))(s, store=InMemoryStore())
    assert out["brief"].role == "Software Engineer" and out["brief"].recommendations.job_title == "Software Engineer"
    assert "role=Software Engineer" in facts_from_stats(s["stats"], s["request"], 30, "Bangalore", "Software Engineer")


def test_salary_concentration_in_one_employer_is_flagged_and_lowers_confidence():
    from scout.salary import salary_stats

    ps = [make_posting(i, company="Oracle", salary=(144_000, 194_000)) for i in range(10)] + \
         [make_posting(50 + i, company=f"Other{i}", salary=(100_000, 150_000)) for i in range(12)]
    st = salary_stats(ps, "USD")
    assert st.top_employer == "Oracle" and round(st.top_employer_share, 2) == round(10 / 22, 2)
    s = _stats_state(5)
    s["stats"].salary = st.model_copy(update={"n_disclosed": 22})
    out = make_write_brief(make_deps(FixtureSource({})))(s, store=InMemoryStore())
    assert all(i.confidence != "high" for i in out["brief"].insights if i.category == "pay")
    assert any("Oracle" in x for x in out["brief"].run_notes.data_limitations)


def test_recency_never_drives_the_outlook_and_capped_facts_omit_it():
    fresh = [make_posting(i, company=f"C{i}", days_ago=1) for i in range(40)]
    stale = [make_posting(i, company=f"C{i}", days_ago=25) for i in range(40)]
    now = datetime.now(timezone.utc)
    a = aggregate(fresh, [], {"k": 400}, 0, True, "USD", now)
    b = aggregate(stale, [], {"k": 400}, 0, True, "USD", now)
    assert a.outlook_score == b.outlook_score and a.outlook == b.outlook  # newest-first sample: dates say nothing
    facts = facts_from_stats(a, HiringRequest(role="x", country="us"))
    assert not any(f.startswith("posted_last_") for f in facts) and any(f.startswith("recency_note=") for f in facts)


def test_computed_salary_band_does_not_list_every_raw_range():
    from scout.render import render_markdown

    s = _stats_state(5)
    s["stats"].salary = s["stats"].salary.model_copy(update={"basis": "postings", "median": 1.0, "p25": 1.0, "p75": 2.0,
                                                           "raw_ranges": [(1.0, 2.0)] * 12, "n_disclosed": 12})
    md = make_write_brief(make_deps(FixtureSource({})))(s, store=InMemoryStore())["brief_md"]
    assert "Disclosed ranges" not in md
    assert not any(f.startswith("disclosed_ranges=") for f in facts_from_stats(s["stats"], s["request"]))


# ── regenerated-sample findings
def test_concentration_is_not_flagged_on_a_handful_of_salaries():
    from scout.salary import salary_stats

    st = salary_stats([make_posting(1, company="Scripbox", salary=(1, 2))] + [make_posting(2 + i, company=f"C{i}") for i in range(3)], "INR")
    assert st.n_disclosed == 1 and st.top_employer_share == 0.0


def test_outlook_reason_is_built_from_stats_not_llm_prose():
    llm = FakeLLM(drafts=[BriefDraft(summary="3 postings.", insights=[], recommended_title="Data Analyst", lead_skills=[],
                                     outlook_reason="Too few candidates for the available talent pool.")])
    s = _stats_state(40)
    brief = make_write_brief(make_deps(FixtureSource({}), llm=llm))(s, store=InMemoryStore())["brief"]
    r = brief.hiring_outlook.reason
    assert "talent pool" not in r and "40" in r and "not measured" in r


def test_empty_or_limitation_market_context_is_dropped():
    for text in ("Candidate supply is not measured.", "Big pool."):
        d = _draft("3 core postings")
        d.market_context = text
        brief = make_write_brief(make_deps(FixtureSource({}), llm=FakeLLM(drafts=[d])))(_stats_state(40), store=InMemoryStore())["brief"]
        assert brief.market_context is None


def test_nationwide_brief_names_the_country_not_its_code():
    s = _stats_state(40)
    s["plan"] = s["plan"].model_copy(update={"where": None})
    out = make_write_brief(make_deps(FixtureSource({})))(s, store=InMemoryStore())
    assert out["brief"].location == "India" and "IN" not in out["brief"].location.split()
    from scout.nodes.understand import make_intake
    note = make_intake(make_deps(FixtureSource({})))({"request": HiringRequest(role="x", country="us"), "user_id": "u"}, store=InMemoryStore())["notes"]
    assert any("all of the United States" in n for n in note)


def test_outlook_reason_states_demand_level_and_scope_without_internal_scores():
    st = _stats_state(40)["stats"]
    from scout.nodes.report import outlook_reason
    r = outlook_reason(st, 30)
    assert "matching postings" in r and "not measured" in r and "score" not in r.lower()


def test_every_brief_says_counts_come_from_one_job_board_and_india_gets_a_stronger_note():
    def limits(country):
        s = _stats_state(40)
        s["request"] = s["request"].model_copy(update={"country": country})
        return make_write_brief(make_deps(FixtureSource({})))(s, store=InMemoryStore())["brief"].run_notes.data_limitations

    assert any("one job board" in x for x in limits("us"))
    assert not any("coverage of India" in x for x in limits("us"))
    assert any("coverage of India" in x and "sample" in x for x in limits("in"))
