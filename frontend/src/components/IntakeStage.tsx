"use client";
import { useState } from "react";
import type { Config, RunRequest } from "@/lib/types";
import { Icon } from "./ui";

const FALLBACK: Config = {
  countries: [{ code: "in", name: "India" }, { code: "us", name: "United States" }, { code: "gb", name: "United Kingdom" }, { code: "au", name: "Australia" }, { code: "ca", name: "Canada" }, { code: "de", name: "Germany" }],
  currencies: { in: "INR", us: "USD", gb: "GBP", au: "AUD", ca: "CAD", de: "EUR" },
  seniority: ["any", "junior", "mid", "senior", "lead"], work_modes: ["any", "remote", "onsite", "hybrid"],
  limits: { page_cap: 6, run_call_budget: 8, min_core: 25 },
};
const cap = (s: string) => s[0].toUpperCase() + s.slice(1);

export function IntakeStage({ config, busy, onSubmit }: { config: Config | null; busy: boolean; onSubmit: (r: RunRequest) => void }) {
  const cfg = config ?? FALLBACK;
  const [role, setRole] = useState("");
  const [country, setCountry] = useState("in");
  const [region, setRegion] = useState("");
  const [seniority, setSeniority] = useState("any");
  const [workMode, setWorkMode] = useState("any");
  const [currency, setCurrency] = useState("");
  const [touched, setTouched] = useState(false);
  const roleError = !role.trim() ? "Enter the role you are hiring for." : role.trim().length > 80 ? "Keep the role under 80 characters." : "";
  const regionError = region.trim().length > 80 ? "Keep the location under 80 characters." : "";
  const currencies = Array.from(new Set(Object.values(cfg.currencies)));

  function submit(e: React.FormEvent) {
    e.preventDefault();
    setTouched(true);
    if (roleError || regionError) return;
    onSubmit({ role: role.trim(), country, region: region.trim() || null, seniority, work_mode: workMode, currency: currency || null });
  }

  return (
    <div className="stage-inner">
      <h1>New market scan</h1>
      <p className="lede">Tell the desk what you are hiring for. It searches live postings, asks only if something is ambiguous, and issues a brief in about a minute.</p>
      <form className="surface form" onSubmit={submit} noValidate>
        <div className="fields">
          <div className="field wide">
            <label htmlFor="role">Role</label>
            <input id="role" className="input" value={role} onChange={(e) => setRole(e.target.value)} placeholder="Data analyst" maxLength={90}
              aria-invalid={touched && !!roleError} aria-describedby="role-h" autoComplete="off" autoFocus />
            {touched && roleError ? <span id="role-h" className="field-error"><Icon name="alert" size={15} />{roleError}</span> : <span id="role-h" className="hint">A job title as employers write it, such as “nurse practitioner” or “backend engineer”.</span>}
          </div>
          <div className="field">
            <label htmlFor="country">Country</label>
            <select id="country" className="select" value={country} onChange={(e) => setCountry(e.target.value)}>
              {cfg.countries.map((c) => <option key={c.code} value={c.code}>{c.name}</option>)}
            </select>
          </div>
          <div className="field">
            <label htmlFor="region">City or region <span className="hint">(optional)</span></label>
            <input id="region" className="input" value={region} onChange={(e) => setRegion(e.target.value)} placeholder="Bangalore" maxLength={90}
              aria-invalid={touched && !!regionError} aria-describedby="region-h" autoComplete="off" />
            {touched && regionError ? <span id="region-h" className="field-error"><Icon name="alert" size={15} />{regionError}</span> : <span id="region-h" className="hint">Leave empty to search the whole country.</span>}
          </div>
          <div className="field wide">
            <span className="label" id="sen-l">Seniority</span>
            <div className="seg" role="radiogroup" aria-labelledby="sen-l">
              {cfg.seniority.map((s) => (
                <label key={s}><input type="radio" name="seniority" value={s} checked={seniority === s} onChange={() => setSeniority(s)} /><span>{cap(s)}</span></label>
              ))}
            </div>
          </div>
          <div className="field">
            <label htmlFor="mode">Work mode</label>
            <select id="mode" className="select" value={workMode} onChange={(e) => setWorkMode(e.target.value)}>
              {cfg.work_modes.map((m) => <option key={m} value={m}>{cap(m)}</option>)}
            </select>
          </div>
          <div className="field">
            <label htmlFor="cur">Report pay in</label>
            <select id="cur" className="select" value={currency} onChange={(e) => setCurrency(e.target.value)}>
              <option value="">Local currency of the country</option>
              {currencies.map((c) => <option key={c} value={c}>{c}</option>)}
            </select>
          </div>
        </div>
        <div className="form-foot sticky-foot">
          <button className={`btn primary ${busy ? "loading" : ""}`} type="submit" disabled={busy}>
            {busy ? <><span className="spin" />Connecting</> : <>Run scan <Icon name="arrow" size={17} /></>}
          </button>
          <span className="hint">Usually ready in about a minute.</span>
        </div>
      </form>
    </div>
  );
}
