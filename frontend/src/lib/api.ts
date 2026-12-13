import type { Config, RunRequest, Sample, ServerEvent } from "./types";

// Set NEXT_PUBLIC_API_URL to call the backend directly (needs CORS); otherwise requests go through
// the same-origin proxy route (src/app/api/[...path]/route.ts), which keeps the SSE stream intact.
const BASE = process.env.NEXT_PUBLIC_API_URL?.replace(/\/$/, "") ?? "";

export class ApiError extends Error {
  constructor(message: string, readonly status = 0) { super(message); }
}

async function problem(res: Response): Promise<string> {
  try {
    const j = await res.json();
    const d = j.detail;
    if (typeof d === "string") return d;
    if (Array.isArray(d) && d[0]?.msg) return String(d[0].msg).replace(/^Value error, /, "");
  } catch { /* not JSON */ }
  return `The server answered ${res.status}.`;
}

export async function getJSON<T>(path: string, signal?: AbortSignal): Promise<T> {
  const res = await fetch(`${BASE}/api${path}`, { signal, cache: "no-store" });
  if (!res.ok) throw new ApiError(await problem(res), res.status);
  return res.json();
}

export const getConfig = () => getJSON<Config>("/config");
export const getSamples = () => getJSON<Sample[]>("/samples");
export const getHealth = (signal?: AbortSignal) => getJSON<{ status: string }>("/health", signal);

/** POST a body and parse the Server-Sent Events that come back, calling `onEvent` for each. */
export async function streamPost(path: string, body: unknown, onEvent: (e: ServerEvent) => void, signal?: AbortSignal) {
  let res: Response;
  try {
    res = await fetch(`${BASE}/api${path}`, {
      method: "POST", headers: { "content-type": "application/json", accept: "text/event-stream" },
      body: JSON.stringify(body), signal, cache: "no-store",
    });
  } catch {
    throw new ApiError("Could not reach the scouting server. Check that it is running and try again.");
  }
  if (!res.ok || !res.body) throw new ApiError(await problem(res), res.status);
  const reader = res.body.getReader();
  const dec = new TextDecoder();
  let buf = "";
  for (;;) {
    const { value, done } = await reader.read();
    if (done) break;
    buf += dec.decode(value, { stream: true });
    let i: number;
    while ((i = buf.indexOf("\n\n")) >= 0) {
      const block = buf.slice(0, i);
      buf = buf.slice(i + 2);
      let event = "message";
      let data = "";
      for (const line of block.split("\n")) {
        if (line.startsWith("event: ")) event = line.slice(7);
        else if (line.startsWith("data: ")) data += line.slice(6);
      }
      if (data) onEvent({ event: event as ServerEvent["event"], data: JSON.parse(data) });
    }
  }
}

export const startRun = (request: RunRequest, userId: string, onEvent: (e: ServerEvent) => void, signal?: AbortSignal) =>
  streamPost("/runs", { request, user_id: userId }, onEvent, signal);

export const resumeRun = (threadId: string, payload: unknown, onEvent: (e: ServerEvent) => void, signal?: AbortSignal) =>
  streamPost(`/runs/${threadId}/resume`, { payload }, onEvent, signal);
