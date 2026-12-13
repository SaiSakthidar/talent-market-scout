from langchain_core.messages import HumanMessage, ToolMessage
from langchain_core.runnables import RunnableLambda

import scout.llm as llm
from fakes import fake_search_llm, make_settings
from scout.llm import PROMPTS, prompt
from scout.schemas import TitleProposal


class _Stub:
    def __init__(self, fn):
        self.fn = fn

    def with_structured_output(self, schema):
        return RunnableLambda(self.fn)


def test_structured_uses_fallback_on_error(monkeypatch):
    def boom(_):
        raise ValueError("malformed output")

    ok = TitleProposal(title="data analyst", variants=[], rationale="fallback")
    monkeypatch.setattr(llm, "get_model", lambda role, s: _Stub(boom))
    monkeypatch.setattr(llm, "_model", lambda spec: _Stub(lambda _: ok))
    monkeypatch.setattr("tenacity.nap.time.sleep", lambda s: None)  # skip retry backoff
    out = llm.structured("reasoning", TitleProposal, make_settings()).invoke("x")
    assert out.rationale == "fallback"


def test_prompts_exist_and_carry_their_key_rules():
    keys = {"clarity": "NOT ambiguity", "questions": "ROLE OPTIONS", "plan": "variants", "search_agent": "DONE",
            "skills": "canonical", "brief": "ONLY numbers that appear in FACTS", "salary": "model knowledge"}
    for name, phrase in keys.items():
        assert phrase in prompt(name), name
    assert len(list(PROMPTS.glob("*.md"))) >= len(keys)


def test_fake_search_llm_paginates_then_stops():
    plan = HumanMessage(content='PLAN:\n{"titles": ["data analyst"], "where": "x", "country": "in", "max_days_old": 30}')
    agent = fake_search_llm()
    m1 = agent.invoke([plan])
    assert m1.tool_calls[0]["args"]["page"] == 1
    t1 = ToolMessage(content='{"title": "data analyst", "page": 1, "count": 63, "returned": 50}', tool_call_id="a")
    m2 = agent.invoke([plan, m1, t1])
    assert m2.tool_calls[0]["args"]["page"] == 2
    t2 = ToolMessage(content='{"title": "data analyst", "page": 2, "count": 63, "returned": 13}', tool_call_id="b")
    assert not agent.invoke([plan, m1, t1, m2, t2]).tool_calls
