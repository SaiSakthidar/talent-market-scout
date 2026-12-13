"""Node-level tests: understand, plan, gather, report."""
import json

from langchain_core.messages import AIMessage, HumanMessage
from langgraph.store.memory import InMemoryStore

from factory import make_adzuna_page, make_posting
from fakes import FakeDecisionModel, FakeLLM, ambiguous_answers, make_deps
from scout.grounding import facts_from_stats, ungrounded
from scout.nodes.gather import make_broaden, make_collect_postings, make_search_agent
from scout.nodes.plan import make_plan_search
from scout.nodes.report import make_aggregate, make_analyse_batch, make_write_brief
from scout.nodes.understand import make_assess_clarity, make_intake
from scout.render import render_markdown
from scout.routing import make_route_clarity, make_route_enough
from scout.schemas import BriefDraft, ClarityAssessment, ClarityResult, ClarifyingQuestion, DraftInsight, HiringRequest, QA, SearchPlan
from scout.sources.base import SourceError
from scout.sources.fixtures import FixtureSource
from scout.stats import aggregate
from scout.tools import make_search_tool
from datetime import datetime, timezone

REQ = HiringRequest(role="Data Analyst", country="in", region="Bangalore")
ENG = HiringRequest(role="Engineer", country="us", region="Texas")
EMPTY = FixtureSource({})


def deps(**kw):
    return make_deps(kw.pop("source", EMPTY), **kw)


# ───────────── understand ─────────────
def test_intake_fills_currency_from_store_prefs():
    store = InMemoryStore()
    store.put(("prefs", "u"), "defaults", {"currency": "USD"})
    out = make_intake(deps())({"request": REQ, "user_id": "u"}, store=store)
    assert out["request"].currency == "USD" and any("preferences" in n for n in out["notes"])


def test_intake_defaults_currency_from_country():
    out = make_intake(deps())({"request": REQ, "user_id": "u"}, store=InMemoryStore())
    assert out["request"].currency == "INR"


def test_assess_clarity_clear_path_has_no_questions():
    out = make_assess_clarity(deps())({"request": REQ, "qa_log": []})
    assert out["clarity"].decision == "clear" and out["clarity"].questions == []


def test_assess_clarity_unclear_uses_clef_topk_as_role_options():
    d = deps(decision_model=FakeDecisionModel(ambiguous_answers()))
    out = make_assess_clarity(d)({"request": ENG, "qa_log": []})
    role_q = next(q for q in out["clarity"].questions if q.field == "role")
    assert role_q.options[:3] == ["Software engineering", "Civil engineering", "Mechanical engineering"]


def test_assess_clarity_falls_back_to_llm_when_clef_down():
    ask = ClarityAssessment(is_clear=False, role_status="ambiguous", region_status="clear", questions=[
        ClarifyingQuestion(id="role", field="role", text="Which?", options=["A", "B"])])
    d = deps(decision_model=FakeDecisionModel(fail=True), llm=FakeLLM(assess=ask))
    out = make_assess_clarity(d)({"request": ENG, "qa_log": []})
    assert out["clarity"].decision == "unclear" and out["clarity"].questions[0].text == "Which?"
    assert any("decision model unavailable" in n for n in out["notes"])


def test_assess_clarity_everything_down_uses_heuristic():
    d = deps(decision_model=FakeDecisionModel(fail=True), llm=FakeLLM(fail={"assess_clarity"}))
    out = make_assess_clarity(d)({"request": ENG, "qa_log": []})
    assert out["clarity"].decision == "unclear" and out["clarity"].questions[0].field == "role"


def test_answered_fields_are_not_asked_again():
    d = deps(decision_model=FakeDecisionModel(ambiguous_answers()))
    qa = [QA(question_id="role", question="?", answer="Software engineering"),
          QA(question_id="region", question="?", answer="Austin")]
    assert make_assess_clarity(d)({"request": ENG, "qa_log": qa})["clarity"].decision == "clear"


def test_route_clarity_stops_after_two_rounds():
    route = make_route_clarity(deps().settings)
    unclear = ClarityResult(decision="unclear")
    assert route({"clarity": unclear, "clarify_rounds": 1}) == "ask_user"
    assert route({"clarity": unclear, "clarify_rounds": 2}) == "plan_search"
    assert route({"clarity": ClarityResult(decision="clear"), "clarify_rounds": 0}) == "plan_search"


# ───────────── plan ─────────────
def test_plan_puts_original_title_first_and_caps_variants():
    llm = FakeLLM(variants=["Analytics Analyst", "data analyst", "insights analyst", "bi analyst"])
    plan = make_plan_search(deps(llm=llm))({"request": REQ, "qa_log": []})["plan"]
    assert plan.title == "data analyst" and plan.variants == ["analytics analyst", "insights analyst"]
    assert plan.est_calls == 3 and plan.where == "Bangalore"


def test_plan_falls_back_to_title_when_llm_fails():
    out = make_plan_search(deps(llm=FakeLLM(fail={"propose_titles"})))({"request": REQ, "qa_log": []})
    assert out["plan"].title == "Data Analyst".lower() and out["plan"].variants == []
    assert any("title planning failed" in n for n in out["notes"])


def test_plan_applies_clarify_answers_to_region():
    qa = [QA(question_id="region", question="?", answer="Austin")]
    assert make_plan_search(deps())({"request": ENG, "qa_log": qa})["plan"].where == "Austin"


# ───────────── gather ─────────────
def _plan(**kw):
    base = dict(title="data analyst", variants=[], country="in", where="Bangalore", page_cap=6, est_calls=1)
    return SearchPlan(**{**base, **kw})


def _tool_msgs(source, calls):
    tool = make_search_tool(source)
    return [tool.invoke({"name": "search_jobs", "args": a, "id": f"id{i}", "type": "tool_call"}) for i, a in enumerate(calls)]


def test_search_agent_trims_tool_calls_to_budget():
    class Greedy:
        def invoke(self, _):
            return AIMessage(content="", tool_calls=[{"name": "search_jobs", "id": f"c{i}", "args": {"title": f"t{i}"}} for i in range(5)])

    d = deps(PAGE_CAP=2)
    d.search_llm = Greedy()
    out = make_search_agent(d)({"messages": [HumanMessage(content="go")], "attempts": 0})
    assert len(out["messages"][0].tool_calls) == 2 and any("budget reached" in n for n in out["notes"])


def test_search_agent_survives_model_failure():
    class Broken:
        def invoke(self, _):
            raise RuntimeError("quota")

    d = deps()
    d.search_llm = Broken()
    out = make_search_agent(d)({"messages": [HumanMessage(content="go")], "attempts": 0})
    assert not out["messages"][0].tool_calls and any("search model failed" in n for n in out["notes"])


def test_collect_postings_counts_dedupes_and_classifies():
    same = "Build dashboards and weekly reports for the finance team using SQL and Power BI."
    p1 = make_adzuna_page(3, 3, title="Data Analyst")
    p2 = make_adzuna_page(3, 3, title="Data Governance Analyst", start_id=1)  # same ids → merged by id
    src = FixtureSource({("data analyst", "bangalore", 1): p1, ("analytics analyst", "bangalore", 1): p2})
    msgs = _tool_msgs(src, [dict(title="data analyst", where="bangalore", country="in"),
                            dict(title="analytics analyst", where="bangalore", country="in")])
    out = make_collect_postings(deps())({"messages": msgs, "plan": _plan(), "postings": [], "counts": {}})
    assert len(out["postings"]) == 3 and out["duplicates_merged"] == 3 and out["api_calls"] == 2
    assert out["counts"]["data analyst @ bangalore / 30d"] == 3
    assert {p.family for p in out["postings"]} <= {"core", "sibling"} and out["pages"]


def test_collect_surfaces_failed_calls_as_notes():
    src = FixtureSource({}, fail_pages={("data analyst", 1): SourceError("timeout", "timed out")})
    msgs = _tool_msgs(src, [dict(title="data analyst", where="x", country="in")])
    out = make_collect_postings(deps())({"messages": msgs, "plan": _plan(), "postings": [], "counts": {}})
    assert out["postings"] == [] and any("failed" in n for n in out["notes"])


def test_route_enough_decisions():
    route = make_route_enough(deps().settings)
    few = [make_posting(i) for i in range(5)]
    assert route({"postings": few, "attempts": 0, "api_calls": 2}) == "broaden"
    assert route({"postings": few, "attempts": 2, "api_calls": 2})[0].node == "analyse_batch"
    many = [make_posting(i, company=f"C{i}") for i in range(120)]
    sends = route({"postings": many, "attempts": 0, "api_calls": 2})
    assert [len(s.arg["postings"]) for s in sends] == [50, 50, 20]
    assert route({"postings": [], "attempts": 2, "api_calls": 4}) == "write_brief"
    assert route({"postings": [], "attempts": 0, "api_calls": 2}) == "broaden"
    assert route({"postings": [make_posting(1, family="sibling")], "attempts": 2, "api_calls": 3}) == "aggregate"


def test_broaden_widens_location_then_days():
    ps = [make_posting(1)]
    state = {"plan": _plan(), "postings": ps, "attempts": 0, "request": REQ, "qa_log": []}
    out = make_broaden(deps())(state)
    assert out["plan"].where == "Karnataka" and out["attempts"] == 1
    assert "where='Karnataka'" in out["messages"][0].content
    out2 = make_broaden(deps())({**state, "plan": out["plan"], "attempts": 1})
    assert out2["plan"].where is None and any("country-wide" in n for n in out2["notes"])
    out3 = make_broaden(deps())({**state, "plan": out2["plan"], "attempts": 2})
    assert out3["plan"].max_days_old == 60


def test_broaden_adds_new_variant_first_when_available():
    d = deps(llm=FakeLLM(variants=["insights analyst"]))
    out = make_broaden(d)({"plan": _plan(), "postings": [make_posting(1)], "attempts": 0, "request": REQ, "qa_log": []})
    assert out["plan"].variants == ["insights analyst"]


# ───────────── report ─────────────
def _state(postings, **kw):
    stats = aggregate(postings, [], {"data analyst @ Bangalore / 30d": len(postings)}, 0, False, "INR", datetime.now(timezone.utc), "INR")
    return {"request": REQ.model_copy(update={"currency": "INR"}), "postings": postings, "stats": stats, "plan": _plan(),
            "qa_log": [], "notes": [], "user_id": "u9", "api_calls": 2, "attempts": 0, **kw}


def _bad(text="about 60% of employers"):
    return BriefDraft(summary=text, insights=[DraftInsight(statement=text, category="demand", fact_keys=[])],
                      recommended_title="Data Analyst", lead_skills=[], outlook_reason="x")


def test_ungrounded_detects_invented_percentage():
    st = _state([make_posting(i, company=f"C{i}") for i in range(3)])
    facts = facts_from_stats(st["stats"], REQ)
    assert "60" in ungrounded(_bad(), facts)
    assert ungrounded(_bad("3 core postings"), facts) == []


def test_write_brief_retries_then_uses_template():
    llm = FakeLLM(drafts=[_bad(), _bad()])
    st = _state([make_posting(i, company=f"C{i}") for i in range(3)])
    out = make_write_brief(deps(llm=llm))(st, store=InMemoryStore())
    assert llm.brief_calls == 2 and "60" not in out["brief"].summary and "60" not in out["brief_md"]
    assert any("template" in n for n in out["notes"])


def test_brief_numbers_come_from_stats_not_the_draft():
    st = _state([make_posting(i, company=f"C{i}") for i in range(30)])
    out = make_write_brief(deps())(st, store=InMemoryStore())
    demand = next(i for i in out["brief"].insights if i.category == "demand")
    assert demand.n_postings == st["stats"].core == 30 and demand.confidence == "high"
    assert out["brief"].market_context.source == "model_knowledge"  # labelled, digit-free context kept
    assert out["brief"].hiring_outlook.verdict == st["stats"].outlook


def test_write_brief_saves_only_preferences_the_user_set():
    store = InMemoryStore()
    make_write_brief(deps())(_state([make_posting(1)], explicit_prefs={"currency": "INR"}), store=store)
    assert store.get(("prefs", "u9"), "defaults").value == {"currency": "INR"}
    store2 = InMemoryStore()  # a currency merely defaulted from the country is not a preference
    make_write_brief(deps())(_state([make_posting(1)]), store=store2)
    assert store2.get(("prefs", "u9"), "defaults").value == {}


def test_aggregate_attaches_labelled_estimate_when_no_salaries():
    ps = [make_posting(i, company=f"C{i}") for i in range(5)]
    out = make_aggregate(deps())({**_state(ps), "batch_results": [], "counts": {}, "pages": {}})
    s = out["stats"].salary
    assert s.basis == "model_estimate" and s.estimate is not None
    brief = make_write_brief(deps())({**_state(ps), "stats": out["stats"]}, store=InMemoryStore())["brief"]
    assert brief.recommendations.salary_band.basis == "model_estimate"
    assert "Estimated (model knowledge, not from postings)" in render_markdown(brief)


def test_aggregate_survives_salary_estimate_failure():
    ps = [make_posting(i, company=f"C{i}") for i in range(5)]
    out = make_aggregate(deps(llm=FakeLLM(fail={"estimate_salary"})))({**_state(ps), "batch_results": [], "counts": {}, "pages": {}})
    assert out["stats"].salary.estimate is None and any("salary estimate unavailable" in n for n in out["notes"])


def test_analyse_batch_error_yields_empty_result_and_note():
    out = make_analyse_batch(deps(llm=FakeLLM(fail={"extract_skills"})))({"batch_id": 3, "postings": [make_posting(1)]})
    assert out["batch_results"][0].items == [] and any("batch 3" in n for n in out["notes"])


def test_analyse_batch_drops_hallucinated_ids():
    out = make_analyse_batch(deps())({"batch_id": 0, "postings": [make_posting(1)]})
    assert [i.posting_id for i in out["batch_results"][0].items] == ["1001"]


def test_market_context_with_digits_is_dropped():
    draft = _bad("3 core postings")
    draft.market_context = "Over 90% of candidates are local."  # invented number in the context line
    # ungrounded() flags it, so the writer retries and finally falls back to the template (no context)
    out = make_write_brief(deps(llm=FakeLLM(drafts=[draft, draft])))(_state([make_posting(1)]), store=InMemoryStore())
    assert out["brief"].market_context is None
