"use client";
import { useEffect, useState } from "react";
import type { LogLine } from "@/lib/describe";
import type { RunRequest } from "@/lib/types";

function Elapsed({ since }: { since: number | null }) {
  const [s, setS] = useState(0);
  useEffect(() => { const t = setInterval(() => setS(Math.floor((Date.now() - (since ?? Date.now())) / 1000)), 1000); return () => clearInterval(t); }, [since]);
  return <span className="elapsed" aria-hidden="true">{String(Math.floor(s / 60)).padStart(2, "0")}:{String(s % 60).padStart(2, "0")}</span>;
}

export function RunStage({ request, label, log, startedAt, resumed }: { request: RunRequest | null; label: string; log: LogLine[]; startedAt: number | null; resumed: boolean }) {
  return (
    <div className="stage-inner">
      <h1>{resumed ? "Continuing the scan" : "The desk is scanning"}</h1>
      <p className="lede">{request ? <>{label}. </> : null}Each line below is a step the desk has actually finished.</p>
      <div className="surface" style={{ padding: "8px 24px 8px" }}>
        <ol className="log" aria-live="polite" aria-label="Desk log">
          {log.map((l) => (
            <li key={l.id} className={l.tone ?? ""}><span className="tick" aria-hidden="true" /><span>{l.text}</span></li>
          ))}
          <li className="live" aria-hidden="true"><span className="tick" /><span>Working <Elapsed since={startedAt} /></span></li>
        </ol>
      </div>
      <div className="surface" style={{ marginTop: 18, padding: 24 }} aria-hidden="true">
        <div className="skel" style={{ height: 22, width: "42%" }} />
        <div className="skel" style={{ height: 14, width: "88%", marginTop: 16 }} />
        <div className="skel" style={{ height: 14, width: "74%", marginTop: 10 }} />
      </div>
    </div>
  );
}
