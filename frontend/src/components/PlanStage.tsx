"use client";
import { useState } from "react";
import type { PlanPayload } from "@/lib/types";
import { Icon } from "./ui";

const DAYS = [7, 14, 30, 60, 90];

export function PlanStage({ plan, request, countryName, onSubmit }: { plan: PlanPayload; request: string; countryName: string; onSubmit: (payload: unknown) => void }) {
  const original = [plan.title, ...plan.variants];
  const [titles, setTitles] = useState(original);
  const [draft, setDraft] = useState("");
  const [where, setWhere] = useState(plan.where ?? "");
  const [days, setDays] = useState(plan.max_days_old);
  const changed = titles.join("|") !== original.join("|") || where.trim() !== (plan.where ?? "") || days !== plan.max_days_old;
  const MAX = 3;

  function add() {
    const t = draft.trim().toLowerCase();
    if (t && !titles.includes(t) && titles.length < MAX) { setTitles([...titles, t]); setDraft(""); }
  }
  function approve() {
    onSubmit(changed ? { action: "edit", titles, where: where.trim() || null, max_days_old: days } : { action: "approve" });
  }

  return (
    <div className="stage-inner">
      <h1>Approve the search plan</h1>
      <p className="lede">{request}. Nothing is fetched until you approve. {plan.rationale}</p>
      <div className="surface">
        <div className="plan-row">
          <div className="label" id="titles-l">Titles to search</div>
          <div>
            <div className="chips" aria-labelledby="titles-l">
              {titles.map((t) => (
                <span className="chip text" key={t}>{t}
                  {titles.length > 1 && <button type="button" aria-label={`Remove ${t}`} onClick={() => setTitles(titles.filter((x) => x !== t))}><Icon name="x" size={13} /></button>}
                </span>
              ))}
            </div>
            {titles.length < MAX && (
              <div className="add-title">
                <input className="input" style={{ height: 36 }} value={draft} placeholder="Add a title" aria-label="Add a job title" maxLength={60}
                  onChange={(e) => setDraft(e.target.value)} onKeyDown={(e) => { if (e.key === "Enter") { e.preventDefault(); add(); } }} />
                <button type="button" className="btn secondary sm" onClick={add} disabled={!draft.trim()}><Icon name="plus" size={15} />Add</button>
              </div>
            )}
            <p className="hint" style={{ marginTop: 8 }}>Related job titles widen coverage. Up to {MAX}.</p>
          </div>
        </div>
        <div className="plan-row">
          <label className="label" htmlFor="where">Location</label>
          <div>
            <input id="where" className="input" style={{ maxWidth: 320 }} value={where} onChange={(e) => setWhere(e.target.value)} placeholder="Whole country" maxLength={80} />
            <p className="hint" style={{ marginTop: 6 }}>Leave empty to search all of {countryName}.</p>
          </div>
        </div>
        <div className="plan-row">
          <label className="label" htmlFor="days">Posted within</label>
          <select id="days" className="select" style={{ maxWidth: 200 }} value={days} onChange={(e) => setDays(Number(e.target.value))}>
            {DAYS.map((d) => <option key={d} value={d}>Last {d} days</option>)}
          </select>
        </div>
        <div className="form-foot" style={{ margin: 0, padding: "20px 28px", borderTop: "1px solid var(--rule-2)" }}>
          <button className="btn primary" onClick={approve} disabled={titles.length === 0}>{changed ? "Approve edited plan" : "Approve and run"} <Icon name="arrow" size={17} /></button>
          {changed && <button className="btn ghost" onClick={() => { setTitles(original); setWhere(plan.where ?? ""); setDays(plan.max_days_old); }}>Reset to proposed</button>}
        </div>
      </div>
    </div>
  );
}
