"""HTTP API: runs the LangGraph agent and streams its progress as Server-Sent Events.

POST /api/runs                      start a run  -> SSE stream (ends at an interrupt or `done`)
POST /api/runs/{thread_id}/resume   answer a pause -> SSE stream (same thread, via the checkpointer)
GET  /api/health | /api/config | /api/samples

Single process only: the checkpointer and Store live in memory (see README: known limitations).
"""
from __future__ import annotations

import json
import os
import uuid
from functools import lru_cache
from pathlib import Path
from typing import Any, Iterator

from fastapi import FastAPI, HTTPException
from fastapi.encoders import jsonable_encoder
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from langchain_core.messages import AIMessage, ToolMessage
from langgraph.types import Command
from pydantic import BaseModel, Field, field_validator

from .config import REPO_ROOT, get_settings
from .deps import Deps, build_live_deps
from .graph import PHASES, build_graph
from .schemas import CURRENCY_BY_COUNTRY, HiringRequest

app = FastAPI(title="Talent Market Scout API", version="1.0.0")
_origins = [o.strip() for o in os.environ.get("CORS_ORIGINS", "http://localhost:3000").split(",") if o.strip()]
app.add_middleware(CORSMiddleware, allow_origins=_origins, allow_methods=["*"], allow_headers=["*"])

SAMPLES_DIR = Path(os.environ.get("SAMPLES_DIR", REPO_ROOT / "samples"))
COUNTRIES = [
    {"code": "in", "name": "India"}, {"code": "us", "name": "United States"},
    {"code": "gb", "name": "United Kingdom"}, {"code": "au", "name": "Australia"},
    {"code": "ca", "name": "Canada"}, {"code": "de", "name": "Germany"},
]


class _Runtime:
    """Holds the graph (built once per process; override `deps` in tests)."""

    deps: Deps | None = None
    graph = None

    @classmethod
    def get(cls):
        if cls.graph is None:
            cls.deps = cls.deps or build_live_deps(get_settings())
            cls.graph = build_graph(cls.deps)
        return cls.graph


class RunBody(BaseModel):
    request: HiringRequest
    user_id: str = Field(default="web", max_length=64)

    @field_validator("request")
    @classmethod
    def _clean(cls, r: HiringRequest) -> HiringRequest:
        role = " ".join(r.role.split())
        if not role:
            raise ValueError("role is required")
        if len(role) > 80 or len(r.region or "") > 80:
            raise ValueError("role and region must be at most 80 characters")
        region = " ".join((r.region or "").split()) or None
        return r.model_copy(update={"role": role, "region": region})


class ResumeBody(BaseModel):
    payload: Any


# ───────────────────────────── SSE helpers ─────────────────────────────
def sse(event: str, data: Any) -> str:
    return f"event: {event}\ndata: {json.dumps(jsonable_encoder(data), ensure_ascii=False)}\n\n"


def summarise(node: str, delta: dict | None) -> dict:
    """A small, UI-friendly description of what a node just did."""
    d = delta or {}
    if node == "intake":
        return {"currency": d["request"].currency}
    if node == "assess_clarity":
        c = d.get("clarity")
        if not c:
            return {}
        s = c.scores
        return {
            "decision": c.decision, "reasons": c.reasons, "questions": len(c.questions),
            "role_top": s.role_top if s else None, "role_top_p": s.role_top_p if s else None,
            "role_specific_p": s.role_specific_p if s else None,
            "region_scope": s.region_scope if s else None, "source": s.source if s else "llm",
        }
    if node in ("plan_search", "approve_plan"):
        p = d.get("plan")
        return {"plan": p.model_dump()} if p else {}
    if node == "search_agent":
        msgs = [m for m in d.get("messages", []) if isinstance(m, AIMessage)]
        return {"calls": [
            {"title": c["args"].get("title"), "page": c["args"].get("page", 1), "where": c["args"].get("where")}
            for m in msgs for c in (m.tool_calls or [])
        ]}
    if node == "tools":
        out = []
        for m in d.get("messages", []):
            if isinstance(m, ToolMessage):
                try:
                    out.append(json.loads(m.content))
                except (ValueError, TypeError):
                    out.append({"error": "unreadable"})
        return {"results": out}
    if node == "collect_postings":
        ps = d.get("postings", [])
        fam = {k: sum(1 for p in ps if p.family == k) for k in ("core", "sibling", "other")}
        return {"unique": len(ps), **fam, "merged": d.get("duplicates_merged", 0), "calls": d.get("api_calls", 0)}
    if node == "analyse_batch":
        b = (d.get("batch_results") or [None])[0]
        return {"batch": b.batch_id if b else None, "postings": len(b.items) if b else 0}
    if node == "aggregate":
        st = d.get("stats")
        return {"core": st.core, "sibling": st.sibling, "employers": st.distinct_employers,
                "outlook": st.outlook} if st else {}
    if node == "broaden":
        return {"note": (d.get("notes") or [""])[-1]}
    return {}


def _run_stream(thread_id: str, payload: Any) -> Iterator[str]:
    graph = _Runtime.get()
    cfg = {"configurable": {"thread_id": thread_id}, "max_concurrency": get_settings().MAX_CONCURRENCY}
    yield sse("run", {"thread_id": thread_id})
    try:
        for update in graph.stream(payload, cfg, stream_mode="updates"):
            for node, delta in update.items():
                if node == "__interrupt__":
                    continue
                yield sse("node", {"node": node, "phase": PHASES.get(node, ""), "summary": summarise(node, delta)})
        snap = graph.get_state(cfg)
        pending = [i.value for t in snap.tasks for i in t.interrupts]
        if pending:
            yield sse("interrupt", pending[0])
            return
        v = snap.values
        if not v.get("brief"):
            yield sse("error", {"message": "The run finished without producing a brief."})
            return
        yield sse("done", {"brief": v["brief"], "markdown": v["brief_md"], "stats": v.get("stats"), "notes": v.get("notes", [])})
    except Exception as e:  # never leave the stream hanging
        yield sse("error", {"message": f"{type(e).__name__}: {str(e)[:300]}"})


def _stream_response(gen: Iterator[str]) -> StreamingResponse:
    return StreamingResponse(
        gen, media_type="text/event-stream",
        headers={"Cache-Control": "no-cache, no-transform", "X-Accel-Buffering": "no", "Connection": "keep-alive"},
    )


# ───────────────────────────────── routes ─────────────────────────────────
@app.get("/api/health")
def health():
    s = get_settings()
    return {"status": "ok", "jobs_mode": s.JOBS_MODE, "decision_model": bool(s.CLOUDFLARE_ACCOUNT_ID and s.CLOUDFLARE_API_TOKEN)}


@app.get("/api/config")
def config():
    s = get_settings()
    return {
        "countries": COUNTRIES,
        "currencies": CURRENCY_BY_COUNTRY,
        "seniority": ["any", "junior", "mid", "senior", "lead"],
        "work_modes": ["any", "remote", "onsite", "hybrid"],
        "limits": {"page_cap": s.PAGE_CAP, "run_call_budget": s.RUN_CALL_BUDGET, "min_core": s.MIN_CORE},
    }


@lru_cache
def _samples() -> list[dict]:
    out = []
    if SAMPLES_DIR.exists():
        for d in sorted(SAMPLES_DIR.iterdir()):
            f = d / "brief.json"
            if f.exists():
                out.append({"id": d.name, "brief": json.loads(f.read_text()),
                            "markdown": (d / "brief.md").read_text() if (d / "brief.md").exists() else ""})
    return out


@app.get("/api/samples")
def samples():
    return _samples()


@app.post("/api/runs")
def start_run(body: RunBody):
    return _stream_response(_run_stream(uuid.uuid4().hex, {"request": body.request, "user_id": body.user_id}))


@app.post("/api/runs/{thread_id}/resume")
def resume_run(thread_id: str, body: ResumeBody):
    graph = _Runtime.get()
    snap = graph.get_state({"configurable": {"thread_id": thread_id}})
    if not snap.next:
        raise HTTPException(404, "No paused run with that id (the server may have restarted).")
    return _stream_response(_run_stream(thread_id, Command(resume=body.payload)))
