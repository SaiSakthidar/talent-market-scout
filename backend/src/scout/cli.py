"""CLI driver: runs the same graph, handles both pauses on stdin (or via flags)."""
from __future__ import annotations

import argparse
import json
import sys
import uuid
from pathlib import Path

from langgraph.types import Command

from .config import get_settings
from .deps import build_live_deps
from .graph import PHASES, build_graph, mermaid
from .schemas import HiringRequest


def run_until_pause(graph, thread_id: str, payload, max_concurrency: int = 3, on_node=None):
    """Stream until the graph finishes or pauses. Returns (interrupt_payload | None, state values)."""
    config = {"configurable": {"thread_id": thread_id}, "max_concurrency": max_concurrency}
    for update in graph.stream(payload, config, stream_mode="updates"):
        for node in update:
            if on_node and node != "__interrupt__":
                on_node(node)
    snap = graph.get_state(config)
    pending = [i.value for t in snap.tasks for i in t.interrupts]
    return (pending[0] if pending else None), snap.values


def _ask(prompt: str) -> str:
    return input(prompt).strip()


def _clarify(payload: dict, answers: dict | None, transcript: list[str]) -> dict:
    out: dict[str, str] = {}
    for q in payload["questions"]:
        opts = q["options"]
        if answers is not None:
            ans = answers.get(q["id"], "")
        else:
            print(f"\n? {q['text']}")
            for i, o in enumerate(opts, 1):
                print(f"   {i}. {o}")
            raw = _ask("   your answer (number or text): ")
            ans = opts[int(raw) - 1] if raw.isdigit() and 1 <= int(raw) <= len(opts) else raw
        out[q["id"]] = ans
        transcript.append(f"- **Q:** {q['text']}  \n  **Options:** {', '.join(opts)}  \n  **A:** {ans or '(no answer)'}")
    return out


def _approve(payload: dict, auto: bool, transcript: list[str]) -> dict:
    plan = payload["plan"]
    titles = [plan["title"], *plan["variants"]]
    transcript.append(f"- **Plan proposed:** titles={titles}, where={plan['where']}, days={plan['max_days_old']}, min calls={payload.get('min_calls')}")
    if auto:
        transcript.append("- **Plan:** approved (auto)")
        return {"action": "approve"}
    print(f"\nSearch plan: titles={titles}  where={plan['where']}  last {plan['max_days_old']} days"
          f"\n  ({plan['rationale']})  ≥{payload.get('min_calls')} API call(s)")
    if _ask("Approve? [Enter = yes, e = edit]: ").lower() != "e":
        transcript.append("- **Plan:** approved")
        return {"action": "approve"}
    edit = {"action": "edit"}
    t = _ask("  titles (comma separated, blank = keep): ")
    if t:
        edit["titles"] = [x.strip() for x in t.split(",")]
    w = _ask("  location (blank = keep, '-' = country-wide): ")
    if w:
        edit["where"] = None if w == "-" else w
    d = _ask("  max days old (blank = keep): ")
    if d.isdigit():
        edit["max_days_old"] = int(d)
    transcript.append(f"- **Plan:** edited by user → {edit}")
    return edit


def cmd_run(a: argparse.Namespace) -> int:
    settings = get_settings()
    deps = build_live_deps(settings)
    graph = build_graph(deps)
    thread = uuid.uuid4().hex
    req = HiringRequest(role=a.role, country=a.country, region=a.region or None, seniority=a.seniority)
    answers = json.loads(a.answers) if a.answers else None
    transcript = [f"# Run transcript\n\nRequest: role={req.role!r}, country={req.country}, region={req.region!r}, "
                  f"seniority={req.seniority}\n\nJobs mode: `{settings.JOBS_MODE}`\n"]
    seen = {"p": None}

    def progress(node: str):
        ph = PHASES.get(node, "")
        if ph != seen["p"]:
            print(f"\n{ph}")
            seen["p"] = ph
        print(f"   ✓ {node}")

    payload, state = run_until_pause(
        graph, thread, {"request": req, "user_id": a.user_id}, settings.MAX_CONCURRENCY, progress
    )
    while payload is not None:
        if payload["type"] == "clarify":
            transcript.append("## Clarifying questions (pause 1)")
            resume = _clarify(payload, answers, transcript)
        else:
            transcript.append("## Search plan (pause 2)")
            resume = _approve(payload, a.auto_approve, transcript)
        payload, state = run_until_pause(graph, thread, Command(resume=resume), settings.MAX_CONCURRENCY, progress)

    brief = state.get("brief")
    if brief is None:
        print("\nNo brief produced.", file=sys.stderr)
        return 1
    print("\n" + state["brief_md"])
    transcript.append("## Run notes\n" + "\n".join(f"- {n}" for n in state.get("notes", [])))
    if a.out:
        out = Path(a.out)
        out.mkdir(parents=True, exist_ok=True)
        (out / "brief.json").write_text(json.dumps(brief.model_dump(mode="json"), indent=2, ensure_ascii=False))
        (out / "brief.md").write_text(state["brief_md"])
        (out / "transcript.md").write_text("\n".join(transcript) + "\n")
        print(f"\nWrote {out}/brief.json, brief.md, transcript.md")
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="scout")
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run", help="run a market scan")
    r.add_argument("--role", required=True)
    r.add_argument("--country", required=True, choices=["in", "us", "gb", "au", "ca", "de"])
    r.add_argument("--region", default="")
    r.add_argument("--seniority", default="any", choices=["any", "junior", "mid", "senior", "lead"])
    r.add_argument("--user-id", default="cli")
    r.add_argument("--out", default="")
    r.add_argument("--auto-approve", action="store_true", help="approve the search plan without asking")
    r.add_argument("--answers", default="", help='JSON answers for clarify questions, e.g. \'{"role":"Software engineering"}\'')
    r.set_defaults(fn=cmd_run)
    g = sub.add_parser("graph", help="print the graph as Mermaid")
    g.set_defaults(fn=lambda a: print(mermaid(build_graph(build_live_deps(get_settings())))) or 0)
    args = ap.parse_args(argv)
    return args.fn(args)


if __name__ == "__main__":
    sys.exit(main())
