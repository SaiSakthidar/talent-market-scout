"""Typed graph state. Each field is explained in docs/superpowers/specs (§5.4)."""
from __future__ import annotations

import operator
from typing import Annotated, TypedDict

from langchain_core.messages import AnyMessage
from langgraph.graph.message import add_messages

from .schemas import (
    QA, BatchSkills, ClarityResult, HiringRequest, MarketBrief, MarketStats, Posting, SearchPlan,
)


class ScoutState(TypedDict, total=False):
    request: HiringRequest                      # form input (+ defaults from Store)
    user_id: str                                # Store namespace key
    explicit_prefs: dict                        # preferences the user set (never defaults) → saved to Store
    clarity: ClarityResult | None               # System 1/2 decision + questions
    qa_log: Annotated[list[QA], operator.add]   # questions asked + answers given
    clarify_rounds: int                         # pauses used (cap 2)
    plan: SearchPlan | None                     # approved/edited search plan
    messages: Annotated[list[AnyMessage], add_messages]  # tool-calling loop
    api_calls: int                              # Adzuna calls used this run
    counts: dict[str, int]                      # Adzuna `count` per query key
    pages: dict[str, int]                       # pages fetched per query key
    postings: list[Posting]                     # deduped, tagged core/sibling/other
    duplicates_merged: int
    reposts_merged: int                         # subset of duplicates_merged: same ad re-published under a new id
    consumed_tool_calls: list[str]              # tool_call ids already parsed
    attempts: int                               # broaden retries (cap 2)
    batch_results: Annotated[list[BatchSkills], operator.add]  # Send fan-in
    stats: MarketStats | None
    brief: MarketBrief | None
    brief_md: str | None
    notes: Annotated[list[str], operator.add]   # assumptions + errors → run notes
