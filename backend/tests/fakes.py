"""Deterministic stand-ins for every external dependency (no network, no cost)."""
from __future__ import annotations

import json
import re
import uuid
from typing import Callable

from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langchain_core.runnables import RunnableLambda

from scout.config import Settings
from scout.deps import Deps
from scout.schemas import (
    BatchSkillsDraft, BriefDraft, ClarifyingQuestion, ClarityAssessment, DraftInsight, PostingSkills,
    SalaryEstimate, TitleProposal,
)
from scout.tools import make_search_tool

FAMILIES = ["software_engineering", "data_analytics", "civil_engineering", "mechanical_engineering"]


class FakeDecisionModel:
    """Answers clarity questions from `clarity_answers`, family questions from `family_fn(title)`."""

    def __init__(self, clarity_answers: dict | Callable[[dict], dict] | None = None, family_fn=None, fail: bool = False):
        self.clarity_answers = clarity_answers
        self.family_fn = family_fn or self.default_family
        self.fail = fail
        self.calls: list[tuple[dict, dict]] = []

    @staticmethod
    def default_family(title: str) -> str:
        t = title.lower()
        if "controller" in t:
            return "other"
        return "sibling" if "governance" in t else "core"

    def decide(self, state: dict, questions: dict) -> dict:
        from scout.clef import DecisionModelError

        self.calls.append((state, questions))
        if self.fail:
            raise DecisionModelError("fake outage")
        if "role_family" in questions:
            a = self.clarity_answers(state) if callable(self.clarity_answers) else self.clarity_answers
            return a if a is not None else clear_answers()
        out = {}
        for qid, q in questions.items():
            title = re.search(r"Posting title: (.*?)\. How does", q["instructions"]).group(1)
            out[qid] = {"type": "choice", "choice": self.family_fn(title)}
        return out


def clear_answers(family: str = "data_analytics", p: float = 0.94, specific: float = 0.9, scope: str = "city") -> dict:
    probs = {f: (1 - p) / 3 for f in FAMILIES if f != family}
    probs[family] = p
    return {
        "role_family": {"type": "choice", "choice": family, "probabilities": probs, "confidence": p},
        "role_specific": {"type": "noul", "noul": specific},
        "region_scope": {"type": "choice", "choice": scope, "probabilities": {scope: 0.9}, "confidence": 0.9},
    }


def ambiguous_answers() -> dict:
    probs = {"software_engineering": 0.41, "civil_engineering": 0.22, "mechanical_engineering": 0.19,
             "electrical_electronics": 0.12, "other": 0.06}
    return {
        "role_family": {"type": "choice", "choice": "software_engineering", "probabilities": probs, "confidence": 0.41},
        "role_specific": {"type": "noul", "noul": 0.15},
        "region_scope": {"type": "choice", "choice": "state", "probabilities": {"state": 0.88}, "confidence": 0.88},
    }


class FakeLLM:
    def __init__(self, variants: list[str] | None = None, salary=(600_000, 1_400_000), drafts: list[BriefDraft] | None = None,
                 fail: set[str] | None = None, assess: ClarityAssessment | None = None):
        self.variants = variants if variants is not None else []
        self.salary = salary
        self.drafts = list(drafts or [])
        self.fail = fail or set()
        self.assess = assess
        self.calls: list[str] = []
        self.brief_calls = 0

    def _maybe_fail(self, name: str):
        self.calls.append(name)
        if name in self.fail:
            raise RuntimeError(f"fake {name} failure")

    def assess_clarity(self, request, qa_log, scores):
        self._maybe_fail("assess_clarity")
        return self.assess or ClarityAssessment(is_clear=True, role_status="clear", region_status="clear")

    def write_questions(self, request, role_options, reasons):
        self._maybe_fail("write_questions")
        qs = []
        if any("role" in r for r in reasons):
            qs.append(ClarifyingQuestion(id="role", field="role", text=f"Which kind of {request.role}?", options=role_options))
        if any("location" in r for r in reasons):
            qs.append(ClarifyingQuestion(id="region", field="region", text=f"All of {request.region}, or one city?",
                                         options=[f"Whole {request.region}", "Austin", "Houston"]))
        return qs

    def propose_titles(self, request, qa_log):
        self._maybe_fail("propose_titles")
        ans = next((q.answer for q in qa_log if q.question_id == "role" and q.answer), "")
        title = f"{ans.split()[0]} {request.role}".lower() if ans else request.role
        return TitleProposal(title=title, variants=self.variants, rationale="fake")

    def extract_skills(self, postings):
        self._maybe_fail("extract_skills")
        return BatchSkillsDraft(items=[
            PostingSkills(posting_id=p.id, skills=["SQL", "Excel"] + (["Power BI"] if k % 2 == 0 else []))
            for k, p in enumerate(postings)
        ])

    def write_brief(self, facts, request, feedback):
        self._maybe_fail("write_brief")
        self.brief_calls += 1
        if self.drafts:
            return self.drafts.pop(0)
        kv = dict(line.split("=", 1) for line in facts if "=" in line)
        return BriefDraft(
            summary=f"{kv['distinct_employers']} employers across {kv['demand_postings']} postings in the last {kv['window_days']} days.",
            insights=[DraftInsight(statement=f"Pay is disclosed in {kv['pay_disclosure_rate']} of postings.",
                                   category="pay", fact_keys=["pay_disclosure_rate"]),
                      DraftInsight(statement=f"{kv['core_postings']} core postings were found.", category="demand",
                                   fact_keys=["core_postings"])],
            recommended_title=kv["role"], lead_skills=["SQL", "Excel"],
            outlook_reason=f"{kv['distinct_employers']} employers are hiring across {kv['demand_postings']} postings (demand-side only).",
            market_context="The local market has a large and deep pool of analytics talent.",
        )

    def estimate_salary(self, request, anchors, sample_titles, currency):
        self._maybe_fail("estimate_salary")
        return SalaryEstimate(low=self.salary[0], high=self.salary[1], currency=currency, rationale="fake estimate")


_Q = re.compile(r"title='(.*?)' where=(None|'.*?') max_days_old=(\d+)")


def fake_search_llm() -> RunnableLambda:
    """Behaves like a competent tool-calling agent: page 1 per title, more pages while count>page*50."""

    def run(messages):
        idx = max(i for i, m in enumerate(messages) if isinstance(m, HumanMessage))
        text = messages[idx].content
        if "PLAN:" in text:
            plan = json.loads(text.split("PLAN:\n", 1)[1].split("\n\n")[0])
            queries = [(t, plan["where"], plan["max_days_old"]) for t in plan["titles"]]
            country = plan["country"]
        elif "BROADENED SEARCH" in text:
            country = re.search(r"country='(\w+)'", text).group(1)
            queries = [(t, None if w == "None" else w.strip("'"), int(d)) for t, w, d in _Q.findall(text)]
        else:
            return AIMessage(content="DONE")
        done = [json.loads(m.content) for m in messages[idx + 1:] if isinstance(m, ToolMessage)]
        for title, where, days in queries:
            ds = [d for d in done if d.get("title") == title]
            if any("error" in d for d in ds):
                continue
            pages = max((d["page"] for d in ds), default=0)
            last = ds[-1] if ds else None
            if pages == 0 or (last["returned"] == 50 and last["count"] > pages * 50):
                return AIMessage(content="", tool_calls=[{
                    "name": "search_jobs", "id": uuid.uuid4().hex,
                    "args": {"title": title, "where": where, "country": country, "page": pages + 1, "max_days_old": days},
                }])
        return AIMessage(content="DONE")

    return RunnableLambda(run)


def make_settings(**over) -> Settings:
    return Settings(_env_file=None, **over)


def make_deps(source, llm=None, decision_model="default", search_llm=None, **settings) -> Deps:
    dm = FakeDecisionModel() if decision_model == "default" else decision_model
    return Deps(make_settings(**settings), llm or FakeLLM(), search_llm or fake_search_llm(), make_search_tool(source), dm)
