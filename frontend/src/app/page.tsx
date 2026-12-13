"use client";
import { useEffect, useMemo, useState } from "react";
import { BriefView } from "@/components/BriefView";
import { ClarifyStage } from "@/components/ClarifyStage";
import { IntakeStage } from "@/components/IntakeStage";
import { PlanStage } from "@/components/PlanStage";
import { RunStage } from "@/components/RunStage";
import { Notice, ScanCycle, ServerState, TopBar } from "@/components/Shell";
import { Isobars } from "@/components/Isobars";
import { OutlookBand } from "@/components/ui";
import { getConfig, getHealth, getSamples } from "@/lib/api";
import { money, pct } from "@/lib/format";
import type { Config, Done, RunRequest, Sample } from "@/lib/types";
import { useScan } from "@/lib/useScan";

function userId(): string {
  try {
    let id = localStorage.getItem("scout-user");
    if (!id) { id = crypto.randomUUID(); localStorage.setItem("scout-user", id); }
    return id;
  } catch { return "web"; }
}

function SampleAside({ sample, onOpen }: { sample: Sample; onOpen: () => void }) {
  const b = sample.brief;
  const band = b.recommendations.salary_band;
  return (
    <aside className="aside" aria-label="Sample bulletin">
      <h2>Sample bulletin</h2>
      <p className="hint" style={{ marginBottom: 14 }}>{b.role}, {b.location}. From a real run on 13 Dec 2026.</p>
      <OutlookBand verdict={b.hiring_outlook.verdict} reason={b.hiring_outlook.reason} confidence={b.hiring_outlook.confidence} compact />
      <dl className="facts">
        <div><dt>Core postings</dt><dd>{b.run_notes.core}</dd></div>
        <div><dt>Adjacent postings</dt><dd>{b.run_notes.sibling}</dd></div>
        <div><dt>Pay disclosed</dt><dd>{pct(band.disclosure_rate)} (n={band.n_disclosed})</dd></div>
        <div><dt>Salary band</dt><dd>{band.low != null && band.high != null ? `${money(band.low, band.currency)} to ${money(band.high, band.currency)}${band.basis === "postings" ? "" : " est."}` : "n/a"}</dd></div>
      </dl>
      <button className="btn secondary sm sample-link" onClick={onOpen}>View the full sample brief</button>
    </aside>
  );
}

export default function Home() {
  const { state, start, resume, reset, show } = useScan();
  const [server, setServer] = useState<ServerState>("checking");
  const [config, setConfig] = useState<Config | null>(null);
  const [samples, setSamples] = useState<Sample[]>([]);
  const [sampleOpen, setSampleOpen] = useState<Done | null>(null);
  const [uid, setUid] = useState("web");
  const [answered, setAnswered] = useState(0);

  useEffect(() => {
    setUid(userId());
    const slow = setTimeout(() => setServer((s) => (s === "checking" ? "waking" : s)), 2500);
    getHealth().then(() => setServer("ready")).catch(() => setServer("down")).finally(() => clearTimeout(slow));
    getConfig().then(setConfig).catch(() => {});
    getSamples().then(setSamples).catch(() => {});
    return () => clearTimeout(slow);
  }, []);

  const requestLabel = useMemo(() => {
    const r = state.request;
    const country = config?.countries.find((c) => c.code === r?.country)?.name ?? r?.country.toUpperCase();
    return r ? `${r.role}, ${r.region ?? country}` : "";
  }, [state.request, config]);

  const countryName = (code: string) => config?.countries.find((c) => c.code === code)?.name ?? code.toUpperCase();
  const home = () => { setSampleOpen(null); setAnswered(0); reset(); };
  const doc = sampleOpen ?? (state.stage === "done" ? state.result : null);
  const stage = sampleOpen ? "done" : state.stage;
  const showAside = stage === "idle" && samples.length > 0;
  const mode = doc ? "doc-mode" : showAside ? "" : "no-aside";

  return (
    <div className={`shell ${mode}`}>
      <TopBar server={server} onHome={home} />
      {!doc && <ScanCycle stage={stage} phase={state.phase} answered={answered} />}
      {doc ? (
        <main><BriefView result={doc} isSample={!!sampleOpen} onNew={home} /></main>
      ) : (
        <main className="stage" id="main">
          <Isobars className="iso-field" tone="ink" />
          {server === "waking" && <Notice tone="warn" title="The server is waking up">Free hosting sleeps when idle. The first request can take up to a minute; you do not need to refresh.</Notice>}
          {server === "down" && stage === "idle" && <Notice tone="err" title="Cannot reach the scouting server" actions={<button className="btn secondary sm" onClick={() => location.reload()}>Try again</button>}>Check that the backend is running (see the README), then retry.</Notice>}
          {state.stage === "error" && (
            <Notice tone="err" title="The scan stopped" actions={<><button className="btn secondary sm" onClick={reset}>Start over</button></>}>{state.error}</Notice>
          )}
          {stage === "idle" || state.stage === "error" ? (
            <IntakeStage config={config} busy={false} onSubmit={(r: RunRequest) => start(r, uid)} />
          ) : stage === "running" ? (
            <RunStage request={state.request} label={requestLabel} log={state.log} startedAt={state.startedAt} resumed={state.log.some((l) => l.node === "plan_search")} />
          ) : stage === "clarify" && state.interrupt?.type === "clarify" ? (
            <ClarifyStage questions={state.interrupt.questions} reasons={state.clarityReasons} request={requestLabel}
              onSubmit={(answers) => { setAnswered(Object.values(answers).filter(Boolean).length); resume(answers); }} />
          ) : stage === "plan" && state.interrupt?.type === "approve_plan" ? (
            <PlanStage plan={state.interrupt.plan} request={requestLabel} countryName={countryName(state.interrupt.plan.country)} onSubmit={(p) => resume(p)} />
          ) : null}
        </main>
      )}
      {showAside && <SampleAside sample={samples[0]} onOpen={() => setSampleOpen({ brief: samples[0].brief, markdown: samples[0].markdown, stats: null, notes: [] })} />}
    </div>
  );
}
