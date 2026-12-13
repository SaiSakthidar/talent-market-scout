"""Phase ③: search_agent ⇄ tools → collect_postings → broaden."""
from __future__ import annotations

import json
from collections import Counter

from langchain_core.messages import AIMessage, HumanMessage, ToolMessage

from ..clarity import classify_family
from ..dedupe import dedupe_detail
from ..deps import Deps
from ..sources.parse import parse_page
from ..state import ScoutState
from .plan import clean_titles


def _tool_messages(state: ScoutState) -> list[ToolMessage]:
    return [m for m in state.get("messages", []) if isinstance(m, ToolMessage)]


def _qkey(a: dict) -> tuple[str, str, int]:
    return (str(a.get("title", "")).strip().lower(), str(a.get("where") or "").strip().lower(), int(a.get("max_days_old") or 30))


def _history(messages: list) -> list[tuple[dict, dict]]:
    """(tool-call args, parsed result) for every completed search_jobs call so far."""
    args_by_id = {c["id"]: c["args"] for m in messages if isinstance(m, AIMessage) for c in (m.tool_calls or [])}
    out = []
    for m in messages:
        if isinstance(m, ToolMessage) and m.tool_call_id in args_by_id:
            try:
                res = json.loads(m.content)
            except (ValueError, TypeError):
                res = {}
            out.append((args_by_id[m.tool_call_id], res if isinstance(res, dict) else {}))
    return out


def guard_calls(calls: list[dict], messages: list, country: str | None) -> tuple[list[dict], int]:
    """Enforce in code what the prompt asks: no repeated query, no page past a short/last page,
    and the plan's country. Returns (kept calls, number dropped)."""
    hist = _history(messages)
    seen = {(_qkey(a), int(a.get("page") or 1)) for a, r in hist if "error" not in r}
    ended: dict[tuple, int] = {}
    for a, r in hist:
        page = int(a.get("page") or 1)
        if "error" not in r and (r.get("returned", 50) < 50 or r.get("count", 0) <= page * 50):
            ended[_qkey(a)] = min(page, ended.get(_qkey(a), page))
    kept: list[dict] = []
    for c in calls:
        a, page = c["args"], int(c["args"].get("page") or 1)
        k = _qkey(a)
        if (k, page) in seen or (k in ended and page > ended[k]):
            continue
        seen.add((k, page))
        kept.append({**c, "args": {**a, "country": country} if country else a})
    return kept, len(calls) - len(kept)


def make_search_agent(deps: Deps):
    s = deps.settings

    def search_agent(state: ScoutState) -> dict:
        done = len(_tool_messages(state))
        ceiling = s.PAGE_CAP if state.get("attempts", 0) == 0 else s.RUN_CALL_BUDGET
        remaining = max(min(ceiling, s.RUN_CALL_BUDGET) - done, 0)
        try:
            ai = deps.search_llm.invoke(state["messages"])
        except Exception as e:
            return {
                "messages": [AIMessage(content="DONE")],
                "notes": [f"error: search model failed ({type(e).__name__}); continuing with postings fetched so far"],
            }
        plan = state.get("plan")
        calls, dropped = guard_calls(list(ai.tool_calls or []), state.get("messages", []), plan.country if plan else None)
        notes: list[str] = []
        if dropped:
            notes.append(f"limitation: skipped {dropped} redundant search call(s) (repeat query or page past the end)")
        if len(calls) > remaining:
            notes.append(f"limitation: call budget reached; {len(calls) - remaining} planned search call(s) skipped")
            calls = calls[:remaining]
        text = ai.content if isinstance(ai.content, str) else "".join(
            b.get("text", "") for b in ai.content if isinstance(b, dict)
        )
        return {"messages": [AIMessage(content=text or "DONE", tool_calls=calls, id=ai.id)], "notes": notes}

    return search_agent


def make_collect_postings(deps: Deps):
    def collect_postings(state: ScoutState) -> dict:
        consumed = list(state.get("consumed_tool_calls", []))
        counts = dict(state.get("counts", {}))
        new, notes = [], []
        calls_made = 0
        for m in _tool_messages(state):
            if m.tool_call_id in consumed:
                continue
            consumed.append(m.tool_call_id)
            calls_made += 1
            art = m.artifact
            if not art:
                try:
                    err = json.loads(m.content)
                    notes.append(f"error: search '{err.get('title')}' page {err.get('page')} failed: {err.get('message')}")
                except (ValueError, TypeError):
                    notes.append("error: a search call failed")
                continue
            count, postings = parse_page(art["raw"], art["variant"])
            counts[art["key"]] = max(count, counts.get(art["key"], 0))
            new += postings
        pages = Counter(m.artifact["key"] for m in _tool_messages(state) if m.artifact)
        unique, same_id, reposts = dedupe_detail(list(state.get("postings", [])) + new)
        merged = same_id + reposts
        todo = [p for p in unique if p.family == "unclassified"]
        role = state["plan"].title
        labelled, fnotes = classify_family(deps.decision_model, role, todo, state["plan"].all_titles)
        by_id = {p.id: p for p in labelled}
        final = [by_id.get(p.id, p) for p in unique]
        return {
            "postings": final,
            "counts": counts,
            "pages": dict(pages),
            "duplicates_merged": state.get("duplicates_merged", 0) + merged,
            "reposts_merged": state.get("reposts_merged", 0) + reposts,
            "consumed_tool_calls": consumed,
            "api_calls": state.get("api_calls", 0) + calls_made,
            "notes": notes + fnotes,
        }

    return collect_postings


def make_broaden(deps: Deps):
    def broaden(state: ScoutState) -> dict:
        plan = state["plan"]
        attempt = state.get("attempts", 0)
        postings = state.get("postings", [])
        core = sum(1 for p in postings if p.family == "core")
        levers = ["variant", "location", "days"]
        order = levers[attempt % 3 :] + levers[: attempt % 3]
        new_plan, how, queries = plan, "", []
        for lever in order:
            if lever == "variant":
                try:
                    prop = deps.llm.propose_titles(state["request"], state.get("qa_log", []))
                    fresh = [t for t in clean_titles([prop.title, *prop.variants], 10) if t not in plan.all_titles]
                except Exception:
                    fresh = []
                if fresh:
                    new_plan = plan.model_copy(update={"variants": [*plan.variants, fresh[0]], "est_calls": plan.est_calls + 1})
                    how, queries = f"added title variant '{fresh[0]}'", [(fresh[0], plan.where, plan.max_days_old)]
                    break
            elif lever == "location" and plan.where:
                areas = [p.area for p in postings if len(p.area) >= 3]
                wider = areas[0][1] if areas and areas[0][1].lower() != plan.where.lower() else None
                new_plan = plan.model_copy(update={"where": wider})
                how = f"widened location from '{plan.where}' to " + (f"'{wider}'" if wider else "country-wide")
                queries = [(plan.title, wider, plan.max_days_old)]
                break
            elif lever == "days" and plan.max_days_old < 60:
                new_plan = plan.model_copy(update={"max_days_old": 60})
                how, queries = "extended the date range to 60 days", [(plan.title, plan.where, 60)]
                break
        if not how:  # nothing left to widen: still consume the attempt so routing terminates
            return {
                "attempts": attempt + 1,
                "messages": [HumanMessage(content="No further broadening is possible. Reply DONE with no tool calls.")],
                "notes": [f"limitation: could not broaden further (core={core})"],
            }
        listing = "\n".join(f"- title={t!r} where={w!r} max_days_old={d}, page 1 first" for t, w, d in queries)
        msg = HumanMessage(content=(
            f"BROADENED SEARCH (attempt {attempt + 1}). Run ONLY these new queries with search_jobs "
            f"(paginate while count > page*50), country={plan.country!r}; do not repeat earlier queries:\n{listing}"
        ))
        return {
            "plan": new_plan, "attempts": attempt + 1, "messages": [msg],
            "notes": [f"assumption: broadened search ({how}) because only {core} core postings were found (minimum {deps.settings.MIN_CORE})"],
        }

    return broaden
