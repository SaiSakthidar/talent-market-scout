"""Routing decisions: pure functions the graph's conditional edges call."""
from __future__ import annotations

from typing import Callable, Literal

from langchain_core.messages import AIMessage
from langgraph.types import Send

from .config import Settings
from .state import ScoutState


def make_route_clarity(settings: Settings) -> Callable[[ScoutState], Literal["ask_user", "plan_search"]]:
    def route_clarity(state: ScoutState):
        if state["clarity"].decision == "clear" or state.get("clarify_rounds", 0) >= settings.MAX_CLARIFY_ROUNDS:
            return "plan_search"
        return "ask_user"

    return route_clarity


def route_tools(state: ScoutState) -> Literal["tools", "collect_postings"]:
    last = state["messages"][-1] if state.get("messages") else None
    return "tools" if isinstance(last, AIMessage) and last.tool_calls else "collect_postings"


def chunks(items: list, size: int) -> list[list]:
    return [items[i : i + size] for i in range(0, len(items), size)]


def make_route_enough(settings: Settings):
    def route_enough(state: ScoutState):
        postings = state.get("postings", [])
        core = [p for p in postings if p.family == "core"]
        if not postings:
            return "write_brief" if state.get("attempts", 0) >= settings.MAX_BROADEN or state.get(
                "api_calls", 0
            ) >= settings.RUN_CALL_BUDGET else "broaden"
        if (
            len(core) < settings.MIN_CORE
            and state.get("attempts", 0) < settings.MAX_BROADEN
            and state.get("api_calls", 0) < settings.RUN_CALL_BUDGET
        ):
            return "broaden"
        if not core:
            return "aggregate"  # only adjacent roles found: still report what exists
        return [
            Send("analyse_batch", {"batch_id": i, "postings": chunk})
            for i, chunk in enumerate(chunks(core, settings.BATCH_SIZE))
        ]

    return route_enough
