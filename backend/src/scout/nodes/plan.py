"""Phase ②: plan_search (Python skeleton + narrow LLM) → approve_plan ⏸."""
from __future__ import annotations

import json

from langchain_core.messages import HumanMessage
from langgraph.types import interrupt

from ..deps import Deps
from ..llm import prompt
from ..schemas import SearchPlan
from ..state import ScoutState
from .common import effective_region


def norm_title(t: str) -> str:
    return " ".join(t.lower().split())


def clean_titles(titles: list[str], cap: int) -> list[str]:
    seen: list[str] = []
    for t in titles:
        n = norm_title(t)
        if n and n not in seen:
            seen.append(n)
    return seen[:cap]


def _plan_message(plan: SearchPlan, extra: str = "") -> HumanMessage:
    body = prompt("search_agent") + "\n\nPLAN:\n" + json.dumps(
        {"titles": plan.all_titles, "where": plan.where, "country": plan.country, "max_days_old": plan.max_days_old}
    )
    return HumanMessage(content=body + (("\n\n" + extra) if extra else ""))


def make_plan_search(deps: Deps):
    s = deps.settings

    def plan_search(state: ScoutState) -> dict:
        req, qa = state["request"], state.get("qa_log", [])
        notes: list[str] = []
        clarity = state.get("clarity")
        if clarity is not None and clarity.decision != "clear":
            notes.append("assumption: request still unclear after clarification; searched the role as given ("
                         + "; ".join(clarity.reasons) + ")")
        try:
            prop = deps.llm.propose_titles(req, qa)
            titles = clean_titles([prop.title, *prop.variants], s.VARIANT_CAP)
            rationale = prop.rationale
        except Exception:
            titles, rationale = [], ""
            notes.append("limitation: title planning failed; searched the requested title only")
        if not titles:
            titles = clean_titles([req.role], 1)
        where = effective_region(req, qa)
        plan = SearchPlan(
            title=titles[0], variants=titles[1:], country=req.country, where=where, max_days_old=30,
            page_cap=s.PAGE_CAP, est_calls=len(titles),
            rationale=rationale or f"Searching '{titles[0]}'" + (f" in {where}" if where else f" across {req.country.upper()}"),
        )
        return {"plan": plan, "notes": notes}

    return plan_search


def make_approve_plan(deps: Deps):
    s = deps.settings

    def approve_plan(state: ScoutState) -> dict:
        plan: SearchPlan = state["plan"]
        decision = interrupt({"type": "approve_plan", "plan": plan.model_dump(), "min_calls": plan.est_calls})
        notes: list[str] = []
        if isinstance(decision, dict) and decision.get("action") == "edit":
            raw = decision.get("titles")
            if raw is None and decision.get("variants") is not None:
                raw = [plan.title, *decision["variants"]]
            titles = clean_titles(list(raw), s.VARIANT_CAP) if raw is not None else plan.all_titles
            if not titles:
                titles = [plan.title]
                notes.append("assumption: plan edit had no titles; restored the original title")
            where = plan.where
            if "where" in decision:
                where = (decision["where"] or "").strip() or None
                if where is None and plan.where is not None:
                    notes.append("assumption: location cleared in plan edit; searching country-wide")
            days = decision.get("max_days_old") or plan.max_days_old
            days = max(1, min(int(days), 90))
            plan = plan.model_copy(update={
                "title": titles[0], "variants": titles[1:], "where": where, "max_days_old": days,
                "est_calls": len(titles),
            })
            notes.append("assumption: search plan edited by the user")
        return {"plan": plan, "messages": [_plan_message(plan)], "notes": notes}

    return approve_plan
