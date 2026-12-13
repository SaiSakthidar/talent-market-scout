export const PHASES = ["Understand", "Plan", "Gather", "Report"] as const;
export const PHASE_INDEX: Record<string, number> = { "① understand": 0, "② plan": 1, "③ gather": 2, "④ report": 3 };

export interface LogLine { id: number; node: string; text: string; tone?: "info" | "ok" | "ask" }

const plural = (n: number, w: string) => `${n} ${w}${n === 1 ? "" : "s"}`;

/** Plain-language sentence for a node event. Internals (calls, pages, scores) stay out of the UI. */
export function describe(node: string, s: any): { text: string; tone?: LogLine["tone"] } | null {
  switch (node) {
    case "intake":
      return { text: "Request received." };
    case "assess_clarity": {
      const field = s.role_top ? String(s.role_top).replace(/_/g, " ") : null;
      if (s.decision === "clear") return { text: field ? `Understood the role as ${field}. No questions needed.` : "The request is clear. No questions needed.", tone: "ok" };
      if (s.decision === "unclear") return { text: "The request could mean more than one thing, so the desk needs a quick answer from you.", tone: "ask" };
      return { text: "Checking whether the request is specific enough." };
    }
    case "plan_search": {
      const p = s.plan;
      if (!p) return null;
      return { text: `Drafted searches for ${plural(1 + p.variants.length, "job title")}${p.where ? ` in ${p.where}` : ""}.` };
    }
    case "approve_plan":
      return { text: "Search plan approved.", tone: "ok" };
    case "search_agent": {
      const titles: string[] = Array.from(new Set((s.calls || []).filter((c: any) => (c.page ?? 1) === 1).map((c: any) => c.title)));
      return titles.length ? { text: `Searching job postings for ${titles.map((t) => `“${t}”`).join(", ")}.` } : null;
    }
    case "tools": {
      const r = (s.results || [])[0];
      if (!r) return null;
      if (r.error) return { text: `Could not search “${r.title}” just now; continuing with what the desk has.`, tone: "ask" };
      return r.page === 1 ? { text: `Found ${r.count} postings for “${r.title}”.` } : null;
    }
    case "collect_postings":
      return { text: `Reviewed ${s.unique} postings: ${s.core} match the role closely, ${s.sibling} are related roles${s.merged ? `, ${plural(s.merged, "duplicate")} removed` : ""}.`, tone: "ok" };
    case "broaden":
      return { text: "Few close matches, so the desk widened the search.", tone: "ask" };
    case "analyse_batch":
      return { text: `Reading the skills asked for in ${plural(s.postings, "posting")}.` };
    case "aggregate":
      return { text: `Worked out the figures from ${s.core} closely matching postings across ${plural(s.employers, "employer")}.`, tone: "ok" };
    case "write_brief":
      return { text: "Brief written and checked against the figures.", tone: "ok" };
    default:
      return null;
  }
}
