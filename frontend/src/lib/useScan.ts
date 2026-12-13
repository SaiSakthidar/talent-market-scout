"use client";
import { useCallback, useEffect, useReducer, useRef } from "react";
import { resumeRun, startRun, ApiError } from "./api";
import { describe, LogLine, PHASE_INDEX } from "./describe";
import type { Done, Interrupt, RunRequest, ServerEvent } from "./types";

export type Stage = "idle" | "running" | "clarify" | "plan" | "done" | "error";

export interface ScanState {
  stage: Stage;
  threadId: string | null;
  phase: number;          // 0..3, the furthest phase reached
  log: LogLine[];
  interrupt: Interrupt | null;
  clarityReasons: string[];
  result: Done | null;
  request: RunRequest | null;
  error: string | null;
  startedAt: number | null;
}

const initial: ScanState = {
  stage: "idle", threadId: null, phase: -1, log: [], interrupt: null, clarityReasons: [],
  result: null, request: null, error: null, startedAt: null,
};

type Action =
  | { t: "begin"; request: RunRequest | null }
  | { t: "resuming" }
  | { t: "event"; e: ServerEvent }
  | { t: "fail"; message: string }
  | { t: "reset" }
  | { t: "show"; result: Done; request?: RunRequest | null };

let lineId = 0;

function reducer(s: ScanState, a: Action): ScanState {
  switch (a.t) {
    case "begin":
      return { ...initial, stage: "running", request: a.request, startedAt: Date.now() };
    case "resuming":
      return { ...s, stage: "running", interrupt: null, error: null };
    case "reset":
      return initial;
    case "show":
      return { ...initial, stage: "done", phase: 3, result: a.result, request: a.request ?? null };
    case "fail":
      return { ...s, stage: "error", error: a.message };
    case "event": {
      const { event, data } = a.e;
      if (event === "run") return { ...s, threadId: data.thread_id };
      if (event === "node") {
        const phase = Math.max(s.phase, PHASE_INDEX[data.phase] ?? s.phase);
        const d = describe(data.node, data.summary);
        const reasons = data.node === "assess_clarity" && data.summary?.reasons ? data.summary.reasons : s.clarityReasons;
        return {
          ...s, phase, clarityReasons: reasons,
          log: d ? [...s.log, { id: ++lineId, node: data.node, text: d.text, tone: d.tone }] : s.log,
        };
      }
      if (event === "interrupt")
        return { ...s, stage: data.type === "clarify" ? "clarify" : "plan", interrupt: data, phase: data.type === "clarify" ? 0 : 1 };
      if (event === "done") return { ...s, stage: "done", phase: 3, result: data, interrupt: null };
      if (event === "error") return { ...s, stage: "error", error: data.message };
      return s;
    }
  }
}

export function useScan() {
  const [state, dispatch] = useReducer(reducer, initial);
  const ctrl = useRef<AbortController | null>(null);
  const settled = useRef(false);

  const consume = useCallback(async (run: (on: (e: ServerEvent) => void, signal: AbortSignal) => Promise<void>) => {
    ctrl.current?.abort();
    const c = new AbortController();
    ctrl.current = c;
    settled.current = false;
    try {
      await run((e) => {
        if (e.event === "interrupt" || e.event === "done" || e.event === "error") settled.current = true;
        dispatch({ t: "event", e });
      }, c.signal);
      if (!settled.current && !c.signal.aborted)
        dispatch({ t: "fail", message: "The connection closed before the scan finished. Your request is safe; run it again." });
    } catch (err) {
      if (c.signal.aborted) return;
      dispatch({ t: "fail", message: err instanceof ApiError ? err.message : "Something went wrong talking to the server." });
    }
  }, []);

  const start = useCallback((request: RunRequest, userId: string) => {
    dispatch({ t: "begin", request });
    return consume((on, signal) => startRun(request, userId, on, signal));
  }, [consume]);

  const resume = useCallback((payload: unknown) => {
    const id = state.threadId;
    if (!id) return Promise.resolve();
    dispatch({ t: "resuming" });
    return consume((on, signal) => resumeRun(id, payload, on, signal));
  }, [consume, state.threadId]);

  const reset = useCallback(() => { ctrl.current?.abort(); dispatch({ t: "reset" }); }, []);
  const show = useCallback((result: Done, request?: RunRequest | null) => dispatch({ t: "show", result, request }), []);
  useEffect(() => () => ctrl.current?.abort(), []);

  return { state, start, resume, reset, show };
}
