"use client";
import { useState } from "react";
import type { ClarifyQuestion } from "@/lib/types";
import { Icon } from "./ui";

const OTHER = "__other__";

export function ClarifyStage({ questions, reasons, request, onSubmit }: { questions: ClarifyQuestion[]; reasons: string[]; request: string; onSubmit: (answers: Record<string, string>) => void }) {
  const [choice, setChoice] = useState<Record<string, string>>({});
  const [other, setOther] = useState<Record<string, string>>({});
  const answer = (q: ClarifyQuestion) => (choice[q.id] === OTHER ? (other[q.id] ?? "").trim() : choice[q.id] ?? "");
  const complete = questions.every((q) => answer(q));
  const n = questions.length;
  return (
    <div className="stage-inner">
      <h1>{n === 1 ? "One question before searching" : `${n} questions before searching`}</h1>
      <p className="lede">“{request}” could point to different markets, and the answer changes which postings are fetched.</p>
      {reasons.filter((r) => !r.startsWith("no city")).length > 0 && (
        <p className="why"><b>Why we are asking:</b> {reasons.filter((r) => !r.startsWith("no city")).map((r) => r.replace(/\s*\(.*?\)/g, "")).join("; ")}.</p>
      )}
      <form className="surface" onSubmit={(e) => { e.preventDefault(); if (complete) onSubmit(Object.fromEntries(questions.map((q) => [q.id, answer(q)]))); }}>
        {questions.map((q) => (
          <div key={q.id} className="q" role="group" aria-labelledby={`q-${q.id}`}>
            <h2 id={`q-${q.id}`}>{q.text}</h2>
            <div className="options" role="radiogroup" aria-labelledby={`q-${q.id}`}>
              {q.options.map((o) => (
                <label key={o} className="option">
                  <input type="radio" name={q.id} checked={choice[q.id] === o} onChange={() => setChoice({ ...choice, [q.id]: o })} /><span className="dot" />{o}
                </label>
              ))}
              {q.allow_other && (
                <label className="option">
                  <input type="radio" name={q.id} checked={choice[q.id] === OTHER} onChange={() => setChoice({ ...choice, [q.id]: OTHER })} /><span className="dot" />
                  <span style={{ flex: 1, display: "flex", alignItems: "center", gap: 12 }}>
                    <span style={{ whiteSpace: "nowrap" }}>Something else</span>
                    <input className="input" style={{ height: 34 }} value={other[q.id] ?? ""} placeholder="Type your answer" aria-label={`${q.text} Your own answer`} maxLength={80}
                      onFocus={() => setChoice({ ...choice, [q.id]: OTHER })} onChange={(e) => setOther({ ...other, [q.id]: e.target.value })} />
                  </span>
                </label>
              )}
            </div>
          </div>
        ))}
        <div className="form-foot" style={{ margin: 0, padding: "20px 28px", borderTop: "1px solid var(--rule-2)" }}>
          <button className="btn primary" type="submit" disabled={!complete}>Continue <Icon name="arrow" size={17} /></button>
          <button className="btn ghost" type="button" onClick={() => onSubmit(Object.fromEntries(questions.map((q) => [q.id, ""])))}>Skip and use defaults</button>
          <span className="hint">Skipping means the desk assumes the broadest reading and says so in the brief.</span>
        </div>
      </form>
    </div>
  );
}
