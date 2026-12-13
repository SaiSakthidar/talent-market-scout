export type Confidence = "high" | "medium" | "low";
export type Verdict = "Favourable" | "Competitive" | "Hard to fill";
export type SalaryBasis = "postings" | "model_estimate_anchored" | "model_estimate";

export interface RunRequest {
  role: string;
  country: string;
  region: string | null;
  seniority: string;
  work_mode: string;
  currency: string | null;
}

export interface Insight {
  statement: string;
  category: "demand" | "pay" | "skills" | "employers";
  confidence: Confidence;
  n_postings: number;
  evidence_ids: string[];
}

export interface SalaryBand {
  low: number | null;
  high: number | null;
  currency: string;
  period: string;
  basis: SalaryBasis;
  n_disclosed: number;
  disclosure_rate: number;
  raw_ranges: [number, number][];
  rationale: string | null;
}

export interface QA { question_id: string; question: string; answer: string }

export interface RunNotes {
  questions_and_answers: QA[];
  search_plan: Record<string, unknown> | null;
  api_calls: number;
  counts: Record<string, number>;
  fetched: number;
  duplicates_merged: number;
  core: number;
  sibling: number;
  excluded: number;
  broaden_retries: number;
  assumptions: string[];
  data_limitations: string[];
  errors: string[];
}

export interface Brief {
  role: string;
  location: string;
  summary: string;
  insights: Insight[];
  recommendations: { job_title: string; salary_band: SalaryBand; lead_skills: string[] };
  hiring_outlook: { verdict: Verdict; reason: string; confidence: Confidence };
  market_context: { text: string; source: string } | null;
  run_notes: RunNotes;
}

export interface Stats {
  core: number;
  sibling: number;
  excluded: number;
  fetched: number;
  distinct_employers: number;
  top_employers: [string, number][];
  skills: { name: string; count: number; share: number; confidence: Confidence }[];
  postings_stating_skills: number;
  outlook_drivers: { label: string; detail: string; rating: "low" | "moderate" | "high" | "normal" | "elevated" | "n/a" }[];
  total_matches: number;
  capped: boolean;
  counts: Record<string, number>;
}

export interface Done { brief: Brief; markdown: string; stats: Stats | null; notes: string[] }

export interface ClarifyQuestion { id: string; field: "role" | "region"; text: string; options: string[]; allow_other: boolean }
export interface PlanPayload {
  title: string; variants: string[]; country: string; where: string | null; max_days_old: number;
  page_cap: number; est_calls: number; rationale: string;
}
export type Interrupt =
  | { type: "clarify"; questions: ClarifyQuestion[] }
  | { type: "approve_plan"; plan: PlanPayload; min_calls: number };

export interface ServerEvent {
  event: "run" | "node" | "interrupt" | "done" | "error";
  data: any; // narrowed in useScan
}

export interface Config {
  countries: { code: string; name: string }[];
  currencies: Record<string, string>;
  seniority: string[];
  work_modes: string[];
  limits: { page_cap: number; run_call_budget: number; min_core: number };
}

export interface Sample { id: string; brief: Brief; markdown: string }
