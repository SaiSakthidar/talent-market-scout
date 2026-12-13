"""Phase ④: analyse_batch (Send) → aggregate (Python numbers) → write_brief (grounded)."""
from __future__ import annotations

from datetime import datetime, timezone

from langgraph.store.base import BaseStore

from ..deps import Deps
from ..grounding import facts_from_stats, fmt_money, fmt_pct, ungrounded
from ..render import render_markdown
from ..salary import check_estimate
from ..schemas import (
    COUNTRY_NAMES, CURRENCY_BY_COUNTRY, BatchSkills, BriefDraft, DraftInsight, HiringOutlook, Insight, MarketBrief,
    MarketContext, MarketStats, PostingSkills, Recommendations, RunNotes, SalaryBand,
)
from ..state import ScoutState
from ..stats import aggregate as compute_stats
from ..stats import volume_confidence

CONCENTRATION = 0.25
STATIC_LIMITS = [
    "Postings come from one job board (Adzuna), so the counts describe what is listed there, not every opening in the market.",
    "Adzuna job descriptions are cut at 500 characters, so skill counts may be understated.",
    "The hiring outlook uses demand-side signals only; candidate supply is not measured.",
]


def make_analyse_batch(deps: Deps):
    def analyse_batch(payload: dict) -> dict:
        postings = payload["postings"]
        ids = {p.id for p in postings}
        try:
            draft = deps.llm.extract_skills(postings)
            items = [i for i in draft.items if i.posting_id in ids]
            return {"batch_results": [BatchSkills(batch_id=payload["batch_id"], items=items)]}
        except Exception as e:
            return {
                "batch_results": [BatchSkills(batch_id=payload["batch_id"], items=[])],
                "notes": [f"error: skill extraction failed for batch {payload['batch_id']} ({type(e).__name__}); "
                          "skills may be understated"],
            }

    return analyse_batch


def _scope(state: ScoutState) -> str:
    """How wide the search area was: nationwide, state-wide or a city."""
    plan = state.get("plan")
    if plan is None or not plan.where:
        return "country"
    c = state.get("clarity")
    s = c.scores.region_scope if c and c.scores else None
    return "state" if s == "state" else "country" if s == "country" else "city"


def make_aggregate(deps: Deps):
    def aggregate(state: ScoutState) -> dict:
        req = state["request"]
        counts, pages = state.get("counts", {}), state.get("pages", {})
        capped = any(c > 50 * pages.get(k, 0) for k, c in counts.items())
        currency = req.currency or CURRENCY_BY_COUNTRY[req.country]
        source_currency = CURRENCY_BY_COUNTRY[req.country]
        stats = compute_stats(
            state.get("postings", []), state.get("batch_results", []), counts,
            state.get("duplicates_merged", 0), capped, currency, datetime.now(timezone.utc), source_currency,
            scope=_scope(state), reposts_merged=state.get("reposts_merged"),
        )
        notes: list[str] = []
        if currency != source_currency:
            notes.append(f"assumption: salaries converted {source_currency}→{currency} with an approximate static rate")
        if capped:
            notes.append("limitation: more postings matched than were fetched (call/page cap); "
                         "totals use Adzuna's count, skills and pay use the fetched sample")
        if stats.salary.basis != "postings" and stats.core > 0:
            try:
                titles = [p.title for p in state["postings"] if p.family == "core"]
                est = deps.llm.estimate_salary(req, stats.salary.raw_ranges, titles, currency)
                est, fix = check_estimate(est, stats.salary.raw_ranges)
                stats.salary.estimate = est
                notes += [f"assumption: {f}" for f in fix]
            except Exception as e:
                notes.append(f"error: salary estimate unavailable ({type(e).__name__})")
        return {"stats": stats, "notes": notes}

    return aggregate


# ───────────────────────────── brief assembly ─────────────────────────────
def template_draft(stats: MarketStats, request, where: str, window: int = 30, role: str | None = None) -> BriefDraft:
    """Deterministic text built only from stats (used when the LLM fails or there is no data)."""
    role = role or request.role
    s = stats.salary
    if stats.core == 0:
        return BriefDraft(
            summary=f"No usable {role} postings were found in {where} in the search window, "
                    "so no market conclusions can be drawn.",
            insights=[DraftInsight(statement="Too few postings were found to analyse this market.",
                                   category="demand", fact_keys=["core_postings"])],
            recommended_title=role, lead_skills=[],
            outlook_reason="Insufficient postings; treated as Competitive with low confidence.",
        )
    ins = [
        DraftInsight(statement=f"{stats.core} core {role} postings found, plus {stats.sibling} adjacent roles; "
                               f"{stats.distinct_employers} distinct employers across both.", category="demand",
                     fact_keys=["core_postings", "adjacent_postings", "distinct_employers"]),
        DraftInsight(statement=f"Pay is disclosed in {fmt_pct(s.disclosure_rate)} of core postings "
                               f"({s.n_disclosed} of {stats.core}).", category="pay",
                     fact_keys=["pay_disclosure_rate"]),
    ]
    if stats.skills:
        top = ", ".join(f"{k.name} ({fmt_pct(k.share)})" for k in stats.skills[:5])
        ins.append(DraftInsight(statement=f"Most requested skills: {top}.", category="skills", fact_keys=["skill"]))
    return BriefDraft(
        summary=f"There are {stats.core} {role} postings (plus {stats.sibling} adjacent roles) in {where} over the "
                f"last {window} days, with {stats.distinct_employers} distinct employers hiring; the market reads as {stats.outlook}.",
        insights=ins, recommended_title=role, lead_skills=[k.name for k in stats.skills[:5]],
        outlook_reason=f"{stats.distinct_employers} employers are hiring across {stats.core + stats.sibling} postings "
                       f"(demand-side signals only; candidate supply is not measured).",
    )


def outlook_reason(stats: MarketStats, window: int) -> str:
    """One plain line explaining the verdict, from the same numbers the rule used (never LLM prose)."""
    tail = " Based on demand signals only; candidate supply is not measured."
    where = {"city": "a city", "state": "a state-wide", "country": "a nationwide"}[stats.scope]
    n = f"{stats.total_matches:,}"
    if stats.core < 10:
        return f"Only {stats.core} close matches were found, too few for a firm view." + tail
    phrase = {"Repeat postings": "repeat postings", "Bulk hiring": "bulk hiring", "Concentration": "a few dominant employers"}
    fired = " and ".join(phrase[d.label] for d in stats.outlook_drivers if d.rating == "elevated" and d.label in phrase)
    if stats.outlook == "Hard to fill":
        return f"High demand ({n} matching postings for {where} search) together with signs of heavy hiring ({fired})." + tail
    if stats.outlook == "Favourable":
        return f"Low demand for the search area ({n} matching postings for {where} search) and no signs of heavy hiring." + tail
    level = stats.outlook_drivers[0].rating if stats.outlook_drivers else "moderate"
    if level == "high":
        return f"High demand ({n} matching postings for {where} search), but the postings show no clear sign of scarcity." + tail
    if level == "low" and stats.outlook_signals:
        return f"Low demand ({n} matching postings for {where} search), with some signs of heavy hiring ({fired})." + tail
    extra = f", with some signs of heavy hiring ({fired})" if stats.outlook_signals else ""
    return f"Moderate demand ({n} matching postings for {where} search){extra}." + tail


def _safe_rationale(text: str) -> str:
    """The estimate's rationale is model prose; drop it if it quotes numbers (the band is the number)."""
    if any(c.isdigit() for c in text):
        return "Typical range for this role and market, from model knowledge (not from postings)."
    return text


def _salary_confidence(stats: MarketStats) -> str:
    s = stats.salary
    if s.basis != "postings":
        return "low"
    if s.top_employer_share >= CONCENTRATION:  # one employer dominates the disclosed pay
        return "medium"
    return "high" if s.n_disclosed >= 20 else "medium"


def assemble(draft: BriefDraft, stats: MarketStats, state: ScoutState, notes: list[str], where: str, role: str, window: int = 30) -> MarketBrief:
    req, postings = state["request"], state.get("postings", [])
    core = [p for p in postings if p.family == "core"]
    disclosed = [p.id for p in core if p.salary_min is not None and not p.salary_predicted]
    skill_conf = stats.skills[0].confidence if stats.skills else "low"
    insights = []
    for i in draft.insights:
        conf, n, ev = {
            "demand": (stats.volume_confidence, stats.core, [p.id for p in core[:5]]),
            "employers": (stats.volume_confidence, stats.core + stats.sibling, [p.id for p in core[:5]]),
            "pay": (_salary_confidence(stats), stats.salary.n_disclosed, disclosed[:5]),
            "skills": (skill_conf, stats.core, []),
        }[i.category]
        insights.append(Insight(statement=i.statement, category=i.category, confidence=conf, n_postings=n, evidence_ids=ev))
    s = stats.salary
    if s.basis == "postings":
        band = SalaryBand(low=s.p25, high=s.p75, currency=s.currency, basis=s.basis, n_disclosed=s.n_disclosed,
                          disclosure_rate=s.disclosure_rate, raw_ranges=s.raw_ranges)
    else:
        e = s.estimate
        band = SalaryBand(low=e.low if e else None, high=e.high if e else None, currency=s.currency, basis=s.basis,
                          n_disclosed=s.n_disclosed, disclosure_rate=s.disclosure_rate, raw_ranges=s.raw_ranges,
                          rationale=_safe_rationale(e.rationale) if e else None)
    known = {k.name.lower() for k in stats.skills}
    lead = [x for x in draft.lead_skills if x.lower() in known] or [k.name for k in stats.skills[:5]]
    ctx = draft.market_context
    if not ctx or any(c.isdigit() for c in ctx) or len(ctx) < 30 or "not measured" in ctx.lower():
        ctx = None  # keep only a substantive, number-free statement
    plan = state.get("plan")
    assumptions = [n.removeprefix("assumption: ") for n in notes if n.startswith("assumption: ")]
    limits = STATIC_LIMITS + [n.removeprefix("limitation: ") for n in notes if n.startswith("limitation: ")]
    if req.country == "in":
        limits.append("Adzuna's coverage of India is thinner than for some other countries (it may not carry every opening, and few Indian postings state pay), so treat these counts as a sample of the market, not its full size.")
    if s.basis != "postings":
        limits.append("The salary range is a model estimate, not computed from postings.")
    if s.top_employer_share >= CONCENTRATION:
        limits.append(f"Pay statistics are dominated by {s.top_employer} ({round(s.top_employer_share * 100)}% of disclosed salaries) and may reflect that employer.")
    if stats.capped:
        limits.append("Only the newest postings were fetched, so recency is not used for the outlook.")
    if stats.core == 0:
        limits.append("No usable postings were found; the brief is not evidence-based.")
    notes_model = RunNotes(
        questions_and_answers=state.get("qa_log", []), search_plan=plan.model_dump() if plan else None,
        api_calls=state.get("api_calls", 0), counts=stats.counts, fetched=stats.fetched,
        duplicates_merged=stats.duplicates_merged, core=stats.core, sibling=stats.sibling, excluded=stats.excluded,
        broaden_retries=state.get("attempts", 0), assumptions=assumptions, data_limitations=limits,
        errors=[n.removeprefix("error: ") for n in notes if n.startswith("error: ")],
    )
    return MarketBrief(
        role=role, location=where, summary=draft.summary, insights=insights,
        recommendations=Recommendations(job_title=draft.recommended_title or role, salary_band=band, lead_skills=lead),
        hiring_outlook=HiringOutlook(verdict=stats.outlook, reason=outlook_reason(stats, window), confidence=stats.outlook_confidence),
        market_context=MarketContext(text=ctx) if ctx else None, run_notes=notes_model,
    )


def make_write_brief(deps: Deps):
    def write_brief(state: ScoutState, *, store: BaseStore) -> dict:
        stats: MarketStats = state.get("stats") or compute_stats(
            [], [], {}, 0, False, state["request"].currency or "USD", datetime.now(timezone.utc)
        )
        req = state["request"]
        plan = state.get("plan")
        window = plan.max_days_old if plan else 30
        where = (plan.where if plan else req.region) or COUNTRY_NAMES[req.country].removeprefix("the ").title()
        role = plan.title.title() if plan else req.role
        facts = facts_from_stats(stats, req, window, where, role)
        notes: list[str] = []
        draft: BriefDraft | None = None
        if stats.core > 0:
            feedback = None
            for attempt in range(2):
                try:
                    cand = deps.llm.write_brief(facts, req, feedback)
                except Exception as e:
                    notes.append(f"error: brief writer failed ({type(e).__name__})")
                    break
                bad = ungrounded(cand, facts)
                if not bad:
                    draft = cand
                    break
                feedback = f"these numbers are not in FACTS: {', '.join(bad)}"
            if draft is None:
                notes.append("limitation: LLM brief text could not be grounded in the computed facts; used the template text")
        else:
            notes.append("limitation: no usable postings; brief states insufficient data")
        draft = draft or template_draft(stats, req, where, window, role)
        brief = assemble(draft, stats, state, list(state.get("notes", [])) + notes, where, role, window)
        ns = ("prefs", state.get("user_id", "anon"))
        existing = store.get(ns, "defaults")
        store.put(ns, "defaults", {**(existing.value if existing else {}), **state.get("explicit_prefs", {})})
        return {"brief": brief, "brief_md": render_markdown(brief), "notes": notes}

    return write_brief
