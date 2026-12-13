"""Assemble the 12-node StateGraph (spec §5.1)."""
from __future__ import annotations

from langgraph.checkpoint.memory import MemorySaver
from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer
from pydantic import BaseModel
from langgraph.graph import END, START, StateGraph
from langgraph.prebuilt import ToolNode
from langgraph.store.memory import InMemoryStore

from . import schemas
from .deps import Deps
from .nodes.gather import make_broaden, make_collect_postings, make_search_agent
from .nodes.plan import make_approve_plan, make_plan_search
from .nodes.report import make_aggregate, make_analyse_batch, make_write_brief
from .nodes.understand import ask_user, make_assess_clarity, make_intake
from .routing import make_route_clarity, make_route_enough, route_tools
from .state import ScoutState

PHASES = {
    "intake": "① understand", "assess_clarity": "① understand", "ask_user": "① understand",
    "plan_search": "② plan", "approve_plan": "② plan",
    "search_agent": "③ gather", "tools": "③ gather", "collect_postings": "③ gather", "broaden": "③ gather",
    "analyse_batch": "④ report", "aggregate": "④ report", "write_brief": "④ report",
}


def checkpoint_serde() -> JsonPlusSerializer:
    """Allow-list our Pydantic types so checkpoints round-trip without deprecation warnings."""
    names = [(schemas.__name__, n) for n, c in vars(schemas).items()
             if isinstance(c, type) and issubclass(c, BaseModel) and c is not BaseModel]
    return JsonPlusSerializer(allowed_msgpack_modules=names)


def build_graph(deps: Deps, checkpointer=None, store=None):
    s = deps.settings
    g = StateGraph(ScoutState)
    g.add_node("intake", make_intake(deps))
    g.add_node("assess_clarity", make_assess_clarity(deps))
    g.add_node("ask_user", ask_user)
    g.add_node("plan_search", make_plan_search(deps))
    g.add_node("approve_plan", make_approve_plan(deps))
    g.add_node("search_agent", make_search_agent(deps))
    g.add_node("tools", ToolNode([deps.tool]))
    g.add_node("collect_postings", make_collect_postings(deps))
    g.add_node("broaden", make_broaden(deps))
    g.add_node("analyse_batch", make_analyse_batch(deps))
    g.add_node("aggregate", make_aggregate(deps))
    g.add_node("write_brief", make_write_brief(deps))

    g.add_edge(START, "intake")
    g.add_edge("intake", "assess_clarity")
    g.add_conditional_edges("assess_clarity", make_route_clarity(s), ["ask_user", "plan_search"])
    g.add_edge("ask_user", "assess_clarity")
    g.add_edge("plan_search", "approve_plan")
    g.add_edge("approve_plan", "search_agent")
    g.add_conditional_edges("search_agent", route_tools, ["tools", "collect_postings"])
    g.add_edge("tools", "search_agent")
    g.add_conditional_edges(
        "collect_postings", make_route_enough(s), ["broaden", "analyse_batch", "aggregate", "write_brief"]
    )
    g.add_edge("broaden", "search_agent")
    g.add_edge("analyse_batch", "aggregate")
    g.add_edge("aggregate", "write_brief")
    g.add_edge("write_brief", END)
    return g.compile(checkpointer=checkpointer or MemorySaver(serde=checkpoint_serde()), store=store or InMemoryStore())


def mermaid(graph) -> str:
    return graph.get_graph().draw_mermaid()
