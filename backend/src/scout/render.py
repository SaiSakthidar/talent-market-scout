"""MarketBrief → readable Markdown."""
from __future__ import annotations

from .grounding import fmt_money, fmt_pct
from .schemas import MarketBrief

_BADGE = {"high": "High", "medium": "Medium", "low": "Low"}


def render_markdown(b: MarketBrief) -> str:
    n = b.run_notes
    sb = b.recommendations.salary_band
    out = [f"# Talent Market Brief: {b.role}, {b.location}", "", "## Summary", b.summary, ""]
    out += ["## Hiring outlook", f"**{b.hiring_outlook.verdict}** (confidence: {_BADGE[b.hiring_outlook.confidence]}). "
            f"{b.hiring_outlook.reason}", ""]
    out += ["## Insights"]
    for i in b.insights:
        out.append(f"- **[{_BADGE[i.confidence]}]** {i.statement} _(n={i.n_postings} postings)_")
    out += ["", "## Recommendations", f"- **Suggested job title:** {b.recommendations.job_title}"]
    if sb.low is not None and sb.high is not None:
        label = {
            "postings": "from disclosed postings (middle 50%)",
            "model_estimate_anchored": "Estimated (model knowledge, not from postings), anchored on a few disclosed postings",
            "model_estimate": "Estimated (model knowledge, not from postings)",
        }[sb.basis]
        out.append(f"- **Salary band (annual, {sb.currency}):** {fmt_money(sb.low, sb.currency)} to "
                   f"{fmt_money(sb.high, sb.currency)}, {label}")
    else:
        out.append("- **Salary band:** not enough pay data to suggest a band")
    out.append(f"- **Pay disclosure:** {sb.n_disclosed} postings disclose pay ({fmt_pct(sb.disclosure_rate)})")
    if sb.raw_ranges and sb.basis != "postings":
        out.append("- **Disclosed ranges:** " + ", ".join(f"{fmt_money(a, sb.currency)} to {fmt_money(c, sb.currency)}" for a, c in sb.raw_ranges))
    if sb.rationale:
        out.append(f"- **Estimate rationale:** {sb.rationale}")
    out.append("- **Lead the job description with:** " + (", ".join(b.recommendations.lead_skills) or "n/a"))
    if b.market_context:
        out += ["", f"> **Context (model knowledge, not from postings, low confidence):** {b.market_context.text}"]
    out += ["", "## Run notes",
            f"- Postings: fetched {n.fetched}, {n.duplicates_merged} duplicates merged; analysed {n.core} core "
            f"(+{n.sibling} adjacent, {n.excluded} excluded). Skills and pay use core postings only.",
            f"- Adzuna total matches: " + (", ".join(f"{k}: {v}" for k, v in n.counts.items()) or "none"),
            f"- API calls: {n.api_calls}; broaden retries: {n.broaden_retries}"]
    if n.questions_and_answers:
        out.append("- Clarifying questions:")
        out += [f"  - Q: {q.question} → A: {q.answer or '(no answer)'}" for q in n.questions_and_answers]
    for title, items in (("Assumptions", n.assumptions), ("Data limitations", n.data_limitations), ("Errors", n.errors)):
        if items:
            out.append(f"- {title}:")
            out += [f"  - {x}" for x in items]
    out += ["", "_Jobs data: The Adzuna API._"]
    return "\n".join(out)
