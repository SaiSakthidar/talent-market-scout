"""Phase ①: intake → assess_clarity (System 1 decides, System 2 words) → ask_user ⏸."""
from __future__ import annotations

from langgraph.store.base import BaseStore
from langgraph.types import interrupt

from ..clarity import (
    build_clarity_questions, clef_state, decide, heuristic_reasons, role_options, scores_from_answers,
    template_questions,
)
from ..clef import DecisionModelError
from ..deps import Deps
from ..schemas import COUNTRY_NAMES, CURRENCY_BY_COUNTRY, QA, ClarifyingQuestion, ClarityResult
from ..state import ScoutState
from .common import answer_for, effective_region, effective_role_text


def make_intake(deps: Deps):
    def intake(state: ScoutState, *, store: BaseStore) -> dict:
        req = state["request"]
        user = state.get("user_id", "anon")
        item = store.get(("prefs", user), "defaults")
        prefs = item.value if item else {}
        notes: list[str] = []
        update: dict = {}
        if not req.currency:
            if prefs.get("currency"):
                update["currency"] = prefs["currency"]
                notes.append(f"assumption: currency from preferences: {prefs['currency']}")
            else:
                update["currency"] = CURRENCY_BY_COUNTRY[req.country]
                notes.append(f"assumption: currency defaulted from country: {update['currency']}")
        if req.seniority == "any" and prefs.get("seniority") not in (None, "any"):
            update["seniority"] = prefs["seniority"]
            notes.append(f"assumption: seniority from preferences: {prefs['seniority']}")
        if not req.region:
            notes.append(f"assumption: no city/region given, searching all of {COUNTRY_NAMES[req.country]}")
        explicit = {k: v for k, v in (("currency", req.currency), ("seniority", req.seniority)) if v and v != "any"}
        return {
            "explicit_prefs": explicit,
            "request": req.model_copy(update=update),
            "notes": notes,
            "clarify_rounds": 0, "api_calls": 0, "attempts": 0, "counts": {}, "pages": {},
            "postings": [], "duplicates_merged": 0, "reposts_merged": 0, "consumed_tool_calls": [], "messages": [],
        }

    return intake


def _by_field(qs: list[ClarifyingQuestion]) -> list[ClarifyingQuestion]:
    """The LLM picks question ids; the graph keys answers by field, so normalise (one per field)."""
    seen: dict[str, ClarifyingQuestion] = {}
    for q in qs:
        seen.setdefault(q.field, q.model_copy(update={"id": q.field, "allow_other": True}))
    return list(seen.values())


def make_assess_clarity(deps: Deps):
    s = deps.settings

    def assess_clarity(state: ScoutState) -> dict:
        req, qa = state["request"], state.get("qa_log", [])
        region = effective_region(req, qa)
        role_resolved = answer_for(qa, "role") is not None
        region_resolved = answer_for(qa, "region") is not None
        notes: list[str] = []
        scores = None
        decision: str | None = None
        reasons: list[str] = []

        if deps.decision_model is not None:
            try:
                answers = deps.decision_model.decide(
                    clef_state(req, effective_role_text(req, qa), region),
                    build_clarity_questions(bool(region)),
                )
                scores = scores_from_answers(answers)
                decision, reasons = decide(
                    scores, region, s.THETA, s.GRAY_LOW, role_resolved, region_resolved
                )
            except (DecisionModelError, KeyError, ValueError, TypeError):
                notes.append("limitation: decision model unavailable; clarity judged by the LLM")
                scores, decision = None, None

        questions: list[ClarifyingQuestion] = []
        if decision in (None, "gray"):  # System 2
            try:
                a = deps.llm.assess_clarity(req, qa, scores)
                questions = [
                    q for q in _by_field(a.questions)
                    if not (q.field == "role" and role_resolved) and not (q.field == "region" and region_resolved)
                ][:3]
                reasons = reasons + ([] if questions else ["LLM judged the request clear"])
                decision = "unclear" if (not a.is_clear and questions) else "clear"
                if decision == "unclear":
                    reasons += [f"LLM: {q.field} ambiguous" for q in questions]
            except Exception:
                notes.append("limitation: clarity LLM unavailable; used a simple heuristic")
                h = [] if role_resolved else heuristic_reasons(req)
                reasons = h
                decision = "unclear" if h else "clear"
                questions = template_questions(req, scores, h) if h else []
        elif decision == "unclear":  # System 1 decided; the LLM only writes the wording
            opts = role_options(scores) if scores else []
            try:
                questions = _by_field(deps.llm.write_questions(req, opts, reasons))
            except Exception:
                questions = template_questions(req, scores, reasons)
            keep = []
            for q in questions:
                if q.field == "role" and (role_resolved or not any("role" in r for r in reasons)):
                    continue
                if q.field == "region" and (region_resolved or not any("location" in r for r in reasons)):
                    continue
                keep.append(q)
            questions = keep[:3] or [q for q in template_questions(req, scores, reasons)][:3]
        if decision == "unclear" and not questions:
            decision = "clear"
        return {"clarity": ClarityResult(decision=decision, scores=scores, questions=questions, reasons=reasons), "notes": notes}

    return assess_clarity


def ask_user(state: ScoutState) -> dict:
    qs = state["clarity"].questions
    answers = interrupt({"type": "clarify", "questions": [q.model_dump() for q in qs]})
    answers = answers if isinstance(answers, dict) else {}
    qa = [QA(question_id=q.id, question=q.text, answer=str(answers.get(q.id, "")).strip()) for q in qs]
    return {"qa_log": qa, "clarify_rounds": state.get("clarify_rounds", 0) + 1}
