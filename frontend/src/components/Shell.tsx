"use client";
import { useEffect, useState } from "react";
import { PHASES } from "@/lib/describe";
import type { Stage } from "@/lib/useScan";
import { issuedAt } from "@/lib/format";
import { Icon, Mark } from "./ui";

function ThemeToggle() {
  const [theme, setTheme] = useState<"light" | "dark">("light");
  useEffect(() => { setTheme(document.documentElement.dataset.theme === "dark" ? "dark" : "light"); }, []);
  const next = theme === "dark" ? "light" : "dark";
  function flip() {
    document.documentElement.dataset.theme = next;
    try { localStorage.setItem("scout-theme", next); } catch { /* private mode: the choice just will not persist */ }
    setTheme(next);
  }
  return (
    <button className="theme-toggle" onClick={flip} aria-label={`Switch to ${next} mode`} title={`Switch to ${next} mode`}>
      <Icon name={theme === "dark" ? "sun" : "moon"} size={19} />
    </button>
  );
}

export type ServerState = "checking" | "ready" | "waking" | "down";

export function TopBar({ server, onHome }: { server: ServerState; onHome: () => void }) {
  const [now, setNow] = useState<string>("");
  useEffect(() => { setNow(issuedAt()); const t = setInterval(() => setNow(issuedAt()), 30_000); return () => clearInterval(t); }, []);
  const label = { checking: "Connecting", ready: "Desk online", waking: "Waking the server, first request can take a minute", down: "Server unreachable" }[server];
  return (
    <header className="topbar">
      <button className="brand" onClick={onHome} aria-label="Talent Market Scout, start a new scan"><Mark /> Talent Market Scout</button>
      <span className={`server ${server}`} role="status"><i />{label}</span>
      <span className="issue" suppressHydrationWarning>{now}</span>
      <ThemeToggle />
    </header>
  );
}

export function ScanCycle({ stage, phase, answered }: { stage: Stage; phase: number; answered: number }) {
  if (stage === "running" && phase < 0) phase = 0;
  const states = PHASES.map((_, i) => {
    if (stage === "idle") return "pending";
    if (stage === "done") return "done";
    if (i < phase) return "done";
    if (i === phase) return stage === "clarify" || stage === "plan" ? "waiting" : stage === "error" ? "pending" : "active";
    return "pending";
  });
  const caption = (s: string, i: number) =>
    s === "done" ? (i === 0 && answered ? `${answered} question${answered > 1 ? "s" : ""} answered` : "Done")
    : s === "active" ? "In progress" : s === "waiting" ? "Needs your decision" : "Not started";
  return (
    <nav className="rail" aria-label="Scan cycle">
      <div className="rail-title">Scan cycle</div>
      <ol>
        {PHASES.map((name, i) => (
          <li key={name} className={`cycle-step ${states[i]}`} aria-current={states[i] === "active" || states[i] === "waiting" ? "step" : undefined}>
            <span className="cycle-mark">{states[i] === "done" ? <Icon name="check" size={14} /> : i + 1}</span>
            <div><div className="cycle-name">{name}</div><div className="cycle-state">{caption(states[i], i)}</div></div>
          </li>
        ))}
      </ol>
      <p className="rail-note">Two points need you: clarifying questions, only if the request is ambiguous, and approval of the search plan before any postings are fetched.</p>
    </nav>
  );
}

export function Notice({ tone, title, children, actions }: { tone: "warn" | "err"; title: string; children?: React.ReactNode; actions?: React.ReactNode }) {
  return (
    <div className={`notice ${tone}`} role={tone === "err" ? "alert" : "status"}>
      <Icon name="alert" />
      <div><b>{title}</b>{children && <div>{children}</div>}{actions && <div className="actions">{actions}</div>}</div>
    </div>
  );
}
