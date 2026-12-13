"""Dependency bundle: the graph is built over this, so tests inject fakes (no network)."""
from __future__ import annotations

from dataclasses import dataclass

from langchain_core.runnables import Runnable
from langchain_core.tools import BaseTool

from .clef import ClefClient, DecisionModel
from .config import Settings
from .llm import LLM, GeminiLLM, make_search_llm
from .sources.adzuna import AdzunaSource
from .sources.base import JobSource, RateLimiter
from .sources.cache import CachedSource, DiskCache, ReplaySource
from .tools import make_search_tool


@dataclass
class Deps:
    settings: Settings
    llm: LLM
    search_llm: Runnable
    tool: BaseTool
    decision_model: DecisionModel | None = None


def build_source(settings: Settings) -> JobSource:
    if settings.JOBS_MODE == "replay":
        return ReplaySource(DiskCache(settings.recordings_dir))
    live = AdzunaSource(
        settings.ADZUNA_ID, settings.ADZUNA_KEY, limiter=RateLimiter(settings.RATE_LIMIT_PER_MIN)
    )
    cache_dir = settings.recordings_dir if settings.JOBS_MODE == "record" else settings.cache_dir
    return CachedSource(live, DiskCache(cache_dir))


def build_live_deps(settings: Settings) -> Deps:
    tool = make_search_tool(build_source(settings))
    clef = (
        ClefClient(settings.CLOUDFLARE_ACCOUNT_ID, settings.CLOUDFLARE_API_TOKEN, settings.CLEF_MODEL)
        if settings.CLOUDFLARE_ACCOUNT_ID and settings.CLOUDFLARE_API_TOKEN
        else None
    )
    return Deps(settings, GeminiLLM(settings), make_search_llm(settings, tool), tool, clef)
