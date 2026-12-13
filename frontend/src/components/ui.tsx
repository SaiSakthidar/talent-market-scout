import type { Confidence, Verdict } from "@/lib/types";

const P: Record<string, string> = {
  check: "M5 12.5l4.5 4.5L19 7.5",
  x: "M6 6l12 12M18 6L6 18",
  plus: "M12 5v14M5 12h14",
  arrow: "M5 12h14M13 6l6 6-6 6",
  download: "M12 4v11M7 11l5 5 5-5M5 20h14",
  printer: "M7 9V4h10v5M7 17H5a1 1 0 0 1-1-1v-6a1 1 0 0 1 1-1h14a1 1 0 0 1 1 1v6a1 1 0 0 1-1 1h-2M7 14h10v6H7z",
  copy: "M9 9h10v11H9zM5 15V4h10",
  alert: "M12 4l9 16H3zM12 10v4.5M12 17.2v.1",
  info: "M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18zM12 11v5M12 8v.1",
  refresh: "M20 11a8 8 0 0 0-14.5-3.5M4 4v4.5h4.5M4 13a8 8 0 0 0 14.5 3.5M20 20v-4.5h-4.5",
  json: "M9 4C6 4 7 8 5 10c2 2 1 6 4 6M15 4c3 0 2 4 4 6-2 2-1 6-4 6",
  doc: "M7 3h7l4 4v14H7zM14 3v4h4M10 12h5M10 16h5",
  sun: "M12 8a4 4 0 1 0 0 8 4 4 0 0 0 0-8zM12 2.5v2M12 19.5v2M2.5 12h2M19.5 12h2M5.3 5.3l1.4 1.4M17.3 17.3l1.4 1.4M18.7 5.3l-1.4 1.4M6.7 17.3l-1.4 1.4",
  moon: "M20 14.2A8 8 0 0 1 9.8 4a8 8 0 1 0 10.2 10.2z",
};

export function Icon({ name, size = 18, className }: { name: keyof typeof P | string; size?: number; className?: string }) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.9" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" className={className}>
      <path d={P[name]} />
    </svg>
  );
}

export function Mark({ size = 26 }: { size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 32 32" fill="none" aria-hidden="true">
      <g stroke="#fff" strokeWidth="1.8" strokeLinecap="round">
        <path d="M3 22c4-9 9-13 14-13s7 3 8 6" opacity=".5" />
        <path d="M6 24c3-6 7-9 11-9s6 2 6 5" opacity=".8" />
        <path d="M10 26c2-3 4-5 7-5" />
      </g>
      <circle cx="21" cy="21" r="2.6" fill="#e1761c" />
    </svg>
  );
}

const LEVEL: Record<Verdict, 1 | 2 | 3> = { Favourable: 1, Competitive: 2, "Hard to fill": 3 };

/** The signature: the hiring outlook issued as a three-level warning band. Level = word + bar count + colour. */
export function OutlookBand({ verdict, reason, confidence, compact = false }: { verdict: Verdict; reason: string; confidence: Confidence; compact?: boolean }) {
  const lvl = LEVEL[verdict];
  return (
    <div className={`band lvl-${lvl}${compact ? " compact" : ""}`} role="group" aria-label={`Hiring outlook: ${verdict}, level ${lvl} of 3`}>
      <div className="band-head">
        <span className="band-title"><small>Level {lvl} of 3</small>{verdict}</span>
        <span className="bars" aria-hidden="true">{[1, 2, 3].map((n) => <s key={n} className={n <= lvl ? "" : "off"} />)}</span>
      </div>
      <div className="band-body">
        <p>{reason}</p>
        {!compact && <div className="meta"><Meter level={confidence} label="Confidence" /></div>}
      </div>
    </div>
  );
}

export function Meter({ level, label }: { level: Confidence; label?: string }) {
  return (
    <span className={`meter ${level}`}>
      <b aria-hidden="true"><i /><i /><i /></b>
      {label ? `${label} ` : ""}{level}
    </span>
  );
}
