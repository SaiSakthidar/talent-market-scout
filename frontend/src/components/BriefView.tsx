"use client";
import { useEffect, useState } from "react";
import type { Done, SalaryBand } from "@/lib/types";
import { download, issuedAt, money, pct, slug } from "@/lib/format";
import { Isobars } from "./Isobars";
import { Icon, Meter, OutlookBand } from "./ui";

function Salary({ band }: { band: SalaryBand }) {
  if (band.low == null || band.high == null) return <p>Not enough pay data to suggest a band for this market.</p>;
  const mids = band.raw_ranges.map(([x, y]) => (x + y) / 2);
  const lo = Math.min(band.low, ...mids) * 0.97;
  const hi = Math.max(band.high, ...mids) * 1.03;
  const at = (v: number) => `${((v - lo) / (hi - lo)) * 100}%`;
  const est = band.basis !== "postings";
  const dots = mids.length;
  return (
    <div>
      <div className={`range ${est ? "est" : ""}`} role="img" aria-label={`Salary band ${money(band.low, band.currency)} to ${money(band.high, band.currency)} per year${est ? ", an estimate" : ", the middle 50% of disclosed salaries"}`}>
        <div className="track">
          <div className="rail-line" />
          {mids.map((m, i) => <i key={i} className="dot" style={{ left: at(m) }} />)}
          <div className="span" style={{ left: at(band.low), width: `calc(${at(band.high)} - ${at(band.low)})` }} />
          <span className="lbl l" style={{ right: `calc(100% - ${at(band.low)})` }}>{money(band.low, band.currency)}</span>
          <span className="lbl h" style={{ left: at(band.high) }}>{money(band.high, band.currency)}</span>
        </div>
        <div className="scale"><span>{money(lo, band.currency)}</span><span>per year</span><span>{money(hi, band.currency)}</span></div>
      </div>
      <div className={`basis ${est ? "est" : ""}`}>
        <Icon name={est ? "info" : "check"} size={15} />
        {est ? "Estimated, model knowledge, not from postings" : `Computed from ${band.n_disclosed} disclosed salaries, middle 50%`}
      </div>
      {dots > 0 && <p className="note-small" style={{ marginTop: 10 }}>Each dot is one disclosed posting ({dots}): {est ? "the estimate is anchored on " + (dots > 1 ? "these" : "this") + "." : "the bar spans the middle 50%."}{est && ` ${band.raw_ranges.map(([x, y]) => `${money(x, band.currency)} to ${money(y, band.currency)}`).join(", ")}.`}</p>}
      {band.rationale && <p className="note-small" style={{ marginTop: 8 }}>{band.rationale}</p>}
    </div>
  );
}

/** Run notes are written for ops; the on-screen document says the same things in plain words. */
function plainLimit(t: string): string | null {
  if (/call budget|search call/i.test(t)) return null;
  if (/more postings matched than were fetched/i.test(t)) return "More postings exist than were reviewed; the most recent ones were prioritised.";
  if (/newest postings were fetched/i.test(t)) return "Only the most recent postings were reviewed, so posting dates are not used for the outlook.";
  return t;
}
function plainAssumption(t: string): string {
  return /^broadened search/i.test(t) ? "Few close matches were found, so the search was widened." : t;
}

export function BriefView({ result, isSample, onNew }: { result: Done; isSample: boolean; onNew: () => void }) {
  const { brief: b, stats, markdown } = result;
  const n = b.run_notes;
  const [when, setWhen] = useState("");
  const [copied, setCopied] = useState(false);
  useEffect(() => setWhen(issuedAt()), []);
  const days = (n.search_plan as { max_days_old?: number } | null)?.max_days_old ?? 30;
  const band = b.recommendations.salary_band;
  const total = Math.max(n.core + n.sibling + n.excluded, 1);
  const file = slug(`${b.role}-${b.location}`);
  const limits = n.data_limitations.map(plainLimit).filter((x): x is string => !!x);

  async function copy() {
    const pay = band.low != null && band.high != null ? ` Salary band ${money(band.low, band.currency)} to ${money(band.high, band.currency)}${band.basis === "postings" ? "" : " (estimate)"}.` : "";
    await navigator.clipboard.writeText(`${b.role}, ${b.location}: hiring outlook ${b.hiring_outlook.verdict}. ${b.summary}${pay}`);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  }

  return (
    <>
      <div className="docbar noprint">
        <button className="btn ghost sm" onClick={onNew}><Icon name="arrow" size={15} />New scan</button>
        <span className="spacer" />
        <button className="btn secondary sm" onClick={copy}><Icon name="copy" size={15} />{copied ? "Copied" : <>Copy<span className="hide-sm"> summary</span></>}</button>
        <button className="btn secondary sm" onClick={() => download(`${file}.md`, markdown, "text/markdown")}><Icon name="doc" size={15} />Markdown</button>
        <button className="btn secondary sm" onClick={() => download(`${file}.json`, JSON.stringify(b, null, 2), "application/json")}><Icon name="json" size={15} />JSON</button>
        <button className="btn primary sm" onClick={() => window.print()}><Icon name="printer" size={15} />Print or save as PDF</button>
      </div>
      <div className="doc-wrap">
        <article className="sheet" aria-label={`Talent market brief: ${b.role}, ${b.location}`}>
          <header className="masthead">
            <Isobars />
            <h1>{b.role}, {b.location}</h1>
            <p className="sub">Talent market brief{isSample ? ": a sample from a real run" : ""}</p>
            <div className="stamp">
              <span>Issued {when}</span>
              <span>Window: last {days} days</span>
              <span>{n.core + n.sibling} postings reviewed</span>
            </div>
          </header>

          <section className="sec">
            <h2>Summary and outlook</h2>
            <OutlookBand verdict={b.hiring_outlook.verdict} reason={b.hiring_outlook.reason} confidence={b.hiring_outlook.confidence} />
            {stats && stats.outlook_drivers?.length > 0 && (
              <dl className="drivers" aria-label="Why this outlook level">
                {stats.outlook_drivers.map((d) => (
                  <div key={d.label} className={d.rating === "elevated" || d.rating === "high" ? "on" : ""}>
                    <dt>{d.label}</dt><dd>{d.detail}</dd><dd className="rate">{d.rating}</dd>
                  </div>
                ))}
              </dl>
            )}
            <p className="summary" style={{ marginTop: 18 }}>{b.summary}</p>
            <p className="note-small" style={{ marginTop: 6 }}>Narrative written by the model from the computed figures; the outlook band above is the verdict.</p>
            {b.market_context && <p className="ctx"><b>Context from model knowledge, not from postings:</b> {b.market_context.text}</p>}
          </section>

          <section className="sec">
            <div className="two">
              <div>
                <h2>Pay</h2>
                <Salary band={band} />
                <dl className="facts" style={{ marginTop: 16 }}>
                  <div><dt>Postings that disclose pay</dt><dd>{band.n_disclosed} ({pct(band.disclosure_rate)})</dd></div>
                </dl>
              </div>
              <div>
                <h2>Postings analysed</h2>
                <div className="split" role="img" aria-label={`${n.core} core, ${n.sibling} adjacent, ${n.excluded} excluded`}>
                  <i style={{ width: `${(n.core / total) * 100}%`, background: "var(--strong)" }} />
                  <i style={{ width: `${(n.sibling / total) * 100}%`, background: "var(--blue)" }} />
                  <i style={{ width: `${(n.excluded / total) * 100}%`, background: "var(--control)" }} />
                </div>
                <div className="legend">
                  <span><i style={{ background: "var(--strong)" }} />Core <b>{n.core}</b></span>
                  <span><i style={{ background: "var(--blue)" }} />Adjacent <b>{n.sibling}</b></span>
                  <span><i style={{ background: "var(--control)" }} />Excluded <b>{n.excluded}</b></span>
                </div>
                <p className="note-small" style={{ marginTop: 10 }}>Skills and pay use core postings only. {n.duplicates_merged > 0 && `${n.duplicates_merged} duplicate listings were merged.`}</p>
                {stats && stats.top_employers.length > 0 && (
                  <dl className="facts">
                    {stats.top_employers.slice(0, 4).map(([name, c]) => <div key={name}><dt>{name}</dt><dd>{c} postings</dd></div>)}
                  </dl>
                )}
              </div>
            </div>
          </section>

          <section className="sec">
            <h2>What the postings show</h2>
            <table className="ev">
              <thead><tr><th>Finding</th><th className="num">Postings</th><th>Confidence</th></tr></thead>
              <tbody>
                {b.insights.map((i, k) => (
                  <tr key={k}><td className="st">{i.statement}</td><td className="num">n={i.n_postings}</td><td className="cf"><Meter level={i.confidence} /></td></tr>
                ))}
              </tbody>
            </table>
            <p className="note-small screen-only" style={{ marginTop: 10 }}>Confidence reflects how many postings stand behind a finding: high from 30, medium from 10, low below that.</p>
          </section>

          <section className="sec">
            <h2>Skills employers ask for</h2>
            {stats && stats.skills.length > 0 ? (
              <>
                {stats.skills.slice(0, 8).map((s, i) => (
                  <div className={`bar-row ${i >= 6 ? "extra" : ""}`} key={s.name}>
                    <span>{s.name}</span>
                    <span className="b" role="img" aria-label={`${s.name}: ${pct(s.share)} of core postings`}><i style={{ width: `${Math.max((s.share / stats.skills[0].share) * 100, 3)}%` }} /></span>
                    <span className="num">{s.count} · {pct(s.share)}</span>
                  </div>
                ))}
                <p className="note-small" style={{ marginTop: 10 }}>Bars are relative to the most requested skill ({pct(stats.skills[0].share)} of core postings); figures show the count and the share of all {n.core} core postings. Only {stats.postings_stating_skills} of them state any skill: Adzuna cuts descriptions at 500 characters, so these counts understate demand.</p>
              </>
            ) : (
              <div className="chips">{b.recommendations.lead_skills.map((s) => <span className="chip plain" key={s}>{s}</span>)}</div>
            )}
          </section>

          <section className="sec">
            <h2>Recommendation for the job ad</h2>
            <dl className="facts" style={{ marginTop: 0 }}>
              <div><dt>Suggested title</dt><dd className="plain">{b.recommendations.job_title}</dd></div>
              <div><dt>Salary band</dt><dd>{band.low != null && band.high != null ? `${money(band.low, band.currency)} to ${money(band.high, band.currency)}${band.basis === "postings" ? "" : " (estimate)"}` : "Not enough data"}</dd></div>
            </dl>
            <p style={{ marginTop: 14, marginBottom: 8, fontWeight: 600 }}>Lead the description with</p>
            <div className="chips">{b.recommendations.lead_skills.map((s) => <span className="chip plain" key={s}>{s}</span>)}</div>
          </section>

          <section className="sec notes">
            <h2>Run notes</h2>
            <p className="note-small">{n.core} closely matching postings were analysed{n.sibling > 0 ? `, with ${n.sibling} related roles counted toward demand` : ""}.{n.broaden_retries > 0 ? " The search was widened because few close matches were found." : ""}</p>
            {n.questions_and_answers.length > 0 && (<><h3>Questions asked</h3><ul>{n.questions_and_answers.map((q, i) => <li key={i}>{q.question} <b>{q.answer || "(no answer, default used)"}</b></li>)}</ul></>)}
            {n.assumptions.length > 0 && (<><h3>Assumptions</h3><ul>{n.assumptions.map((a, i) => <li key={i}>{plainAssumption(a)}</li>)}</ul></>)}
            {limits.length > 0 && (<><h3>Limits of this data</h3><ul>{limits.map((a, i) => <li key={i}>{a}</li>)}</ul></>)}
            {n.errors.length > 0 && (<><h3>Incomplete searches</h3><ul><li>Part of the search could not be completed, so some figures may be incomplete.</li></ul></>)}
          </section>

          <footer className="foot"><span>Jobs data: The Adzuna API. Pay and skill figures come from listed postings; estimates are labelled.</span><span>Talent Market Scout</span></footer>
        </article>
      </div>
    </>
  );
}
