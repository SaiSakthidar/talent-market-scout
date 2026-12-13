# Talent Market Scout Agent: Assumptions & Decisions Log

Running log of decisions made during design. Status: **D** = decided, **P** = proposed (pending confirmation), **O** = open.

## Context
- Take-home project: a human-in-the-loop talent-market agent. Deliverables: public repo, sample runs, a short write-up and a demo.
- The agent will be run live on roles chosen by someone else, so reliability matters more than extras.
- Task documents and secrets must never be committed (see `.gitignore`).

## Input / Intake
- **D**: Input is **structured parameters via a UI form**, not a free-text prompt. No LLM parsing step at intake.
- **P**: Form fields:
  - Role* (free text)
  - Country* (dropdown, limited to Adzuna-supported countries)
  - City/Region (free text, optional)
  - Seniority (dropdown, default "Any")
  - Work mode (dropdown: Any / Remote / Onsite / Hybrid)
  - Currency (dropdown, default "Auto" = derived from country)
- **P**: An empty City/Region means a country-wide search. This is an assumption recorded in the run notes, not a clarifying question.
- **P**: "Any" seniority / work mode is an explicit valid choice, never treated as ambiguous.

## Clarity check ("Request clear?")
- **P**: A request is "clear" when it maps to one unambiguous Adzuna search. Ambiguity counts only if it would change the search results.
- **P**: Only the free-text fields (Role, City/Region) are assessed. Dropdown fields are clear by construction.
- **P**: Layered check:
  1. Deterministic Python checks (required fields present).
  2. LLM assessor with structured output (`ClarityAssessment`): per-field status clear / ambiguous / missing, interpretations, default assumption, ≤3 questions.
  3. (Optional, O) Adzuna category-distribution probe: one cheap call for the raw role; if results spread across categories, that is evidence of ambiguity.
- **P**: After resume, re-assess. Vague answer means re-ask at most once, then proceed with `default_assumption` and record it in the run notes.
- **P**: Clarifying questions render as a form (options + "Other" text) in the UI.

## Data & Analysis
- **P**: Jobs API = Adzuna (`in` and `us` support both sample runs).
- **P**: All numbers (counts, median, IQR, pay-disclosure share, recency) are computed deterministically in Python. The LLM only does per-posting skill extraction, title normalisation and narrative.
- **P**: Adzuna `salary_is_predicted=1` postings are excluded from "disclosed pay" stats.
- **P**: Known limitation: Adzuna descriptions are truncated (~500 chars), which limits skill extraction recall.

## LLM layer
- **D**: Primary provider is **Gemini**, but the code must be **model-agnostic**.
- **P**: All models are created through a single factory using LangChain `init_chat_model("provider:model")`. Model strings come from `.env`/config, so nodes never import a provider SDK.
- **P**: Three model roles, each configurable separately:
  - `REASONING_MODEL`: clarity assessment, search planning/tool calling, brief writing (e.g. a Gemini Pro-class model)
  - `FAST_MODEL`: per-batch skill extraction (e.g. a Gemini Flash-class model)
  - `FALLBACK_MODEL`: used via `.with_fallbacks()` on malformed output / errors (can be a different provider)
- **P**: Pydantic schemas kept provider-portable: flat-ish, no `dict[str, Any]`, minimal unions, `Literal` enums, descriptions on every field.
- **P**: Gemini free-tier rate limits mean bounded concurrency for parallel batches (`max_concurrency`) + retry with exponential backoff.
- **P**: Agnosticism is claimed in the README only if verified by running at least once on a second provider.

## Jobs API budget (critical constraint)
- **D**: Adzuna key is on a **test plan pending activation: 5 hits/min, 25/day, 25/month**. Search is available for IN and US (plus UK, AU, CA, DE, etc.).
- **P**: Max 50 results per page, so 200+ postings costs ≥4 calls. A full run with retries may cost ~3–8 calls, which is only a handful of live runs per month on this plan.
- **P**: Mitigations:
  - On-disk response cache keyed by normalized query params (identical query = 0 hits).
  - Record/replay mode: record real responses once, then develop and test against fixtures.
  - Per-run **call budget** in graph state; the "enough postings?" router also respects the remaining budget.
  - Client-side rate limiter (≤5/min) + backoff on 429 / timeouts.
  - Jobs source behind an interface, so a second API can be added as a fallback.
- **P**: Drop the Adzuna category probe from the clarity check (it costs hits). The clarity check is LLM-only.
- **O**: Confirm activated limits before any live demo. If still 25/month, protect the budget.

- **P**: Adzuna search facts (docs, 2026-12-13): `GET /v1/api/jobs/{country}/search/{page}?app_id&app_key&...`; descriptions are snippets only; per-result fields include `salary_is_predicted`, `created`, `category`, `company.display_name`, `location.area`.
- **O (verify on first live call)**: params beyond docs examples (`title_only`, `max_days_old`, `what_or`, `salary_include_unknown`, `sort_by=date`), `results_per_page` max (believed 50), top-level `count`/`mean` fields.
- **D (from plan page)**: Histogram / top_companies endpoints are NOT available for IN/US on our plan. Compute salary distribution and top employers ourselves.
- **P**: If top-level `count` exists, use it as the market-volume signal (1 call) and analyse a fetched sample. Report both.
- **O**: Does Adzuna search expand synonyms / match semantically? Its blog claims its newer search "understands what jobseekers really mean", but the API behaviour is unverified. The design holds either way (title variants + dedupe + relevance filter). Measure during recording: new postings added per extra title variant after dedupe; cut the variant cap if marginal gain is <5%.
- **P**: Terms: personal/academic research use OK; commercial use needs an Adzuna licence. README cites "The Adzuna API" and notes this limitation.

### Live test call #1 (2026-12-13): `in`, what="data analyst", where="bangalore", 50/page, max_days_old=30, sort_by=date
- Saved: `data/recordings/in_data-analyst_bangalore_p1.json` (use as a replay fixture). Budget used: 1 call.
- **D**: Key works. Top-level `count` (198) and `mean` exist. `results_per_page=50` honoured. `max_days_old` + `sort_by=date` accepted (all 50 created within the last 4 days).
- **D**: Descriptions are capped at exactly 500 chars.
- **D**: **Precision is poor**: roughly 1/3 of titles are genuinely data-analyst roles; the rest are Data Engineer, Designer, Software Engineer, Finance Ops, etc. The match appears to use the full description (a snippet without "analyst" still matched). The relevance filter is mandatory.
- **D**: **Salary is rare in India**: 2/50 postings have any salary (both disclosed, `salary_is_predicted=0`). Salary insights for India will usually be Low confidence. The brief must say so, and the salary band recommendation needs a fallback/caveat. Adzuna's top-level `mean` is unexplained (source unclear), so do not use it as evidence.
- **D**: Same title + company repeats with different ids (Cisco "Data Analyst" ×2, etc.): multiple openings or reposts. Dedupe policy needed: count as separate openings for demand, but collapse for skills? (O)
- **D**: `contract_time` is missing in 29/50; there is also an extra `adref` field.
- **O**: Synonym expansion is still undetermined (results look like a broad full-text match, not narrow semantic).

### Live test call #2 (2026-12-13): same, but `title_only="data analyst"` instead of `what`
- Saved: `data/recordings/in_titleonly-data-analyst_bangalore_p1.json`. Budget used so far: 2 calls.
- **D**: `title_only` works. count 63 (vs 198 with `what`). All 50 results contain both words in the title (32 as the exact phrase, 18 as separate words, e.g. "Data Management Analyst").
- **D**: Precision rises from ~26% to ~65–85% (remaining noise: "Analyst - Data Engineer", "Data Management Financial Controller-Analyst", governance/management analysts = borderline).
- **D**: No recall lost: all relevant titles from call #1 also appear in call #2 (same ids).
- **D**: `title_only` = all words must be in the title, any order; NOT phrase-exact and NO synonym expansion (no "BI Analyst", "Analytics Associate"). Synonym recall is our job (title variants).
- **D**: `max_days_old=30` looks respected (oldest result Nov 20, within 30 days).
- **D**: The Adzuna search mode for the tool is **`title_only`** + LLM title variants + relevance filter for borderline roles. `count` from `title_only` is the demand estimate (63, still includes some borderline roles).
- **D**: Bangalore Data Analyst ≈ 63 matches in 30 days → 2 pages to fetch all → fits budget.
- **D**: Salary in call #2: 3/50 present, all disclosed. Confirms India salary sparsity.
- **D (user)**: "Analyst - Data Engineer" counts as relevant (hybrid analyst role). The relevance filter should be inclusive of hybrid titles that contain the core role.

### Live test call #3 (2026-12-13): multi-title in one call: `title_only="analyst"` + `what_or="data analytics bi insights reporting"`
- Saved: `data/recordings/in_titleonly-analyst_whator-data-bi_bangalore_p1.json`. Budget used so far: 3 calls.
- **D**: It does NOT work as "any of these titles". `what_or` matches the words anywhere in the ad, so it effectively means "any analyst in Bangalore": count 740, all 50 results from the last ~1 day.
- **D**: Of 50: 8 data analysts, 4 genuine synonyms (Insights Analyst, Digital Analytics Analyst), 12 adjacent (business/product/marketing analyst), 26 unrelated (finance, tax, IT support, cybersecurity). Precision ~24%.
- **D (docs)**: `what`, `what_and`, `what_phrase`, `what_or` all match title OR description; `what_or` is the only OR operator. `title_only` = "Keywords to find, but only in the title. Multiple terms may be space separated." Calls #2/#3 show it behaves as AND (count 63; all titles had every word).
- **D**: Adzuna has no "title A OR title B" operator. **One `title_only` call per title variant** is the strategy; variants are capped by budget.
### Live test call #4 (2026-12-13): `title_only="business analyst"`, Bangalore
- Saved: `data/recordings/in_titleonly-business-analyst_bangalore_p1.json`. Budget used so far: 4 calls.
- **D**: count 132 (3 pages). 50 results span Dec 4–13; 34 distinct companies (top: RTX 4, Trigent 4, Amazon 3).
- **D**: The `title_only` AND behaviour generalises: every title contains both words, but because word order is free, it pulls **sibling families**: classic BA (~30), Business Systems Analyst (~11), Business Intelligence Analyst (3, actually a data/BI role), Business Integration / Process / Technology Analyst.
- **D**: Salary present 6/50 (12%), all disclosed: better than Data Analyst (4–6%) but still thin.
- **D**: 8 ads overlapped with earlier calls. Cross-variant dedupe is needed.
### Live test call #5 (2026-12-13): `results_per_page=100`, `title_only="data analyst"`, Bangalore
- Saved: `data/recordings/in_titleonly-data-analyst_bangalore_rpp100.json`. Budget used so far: 5 calls.
- **D**: Silently capped at **50 per page** (HTTP 200, count 63, returned 50). One page = one call; pagination is required when count > 50.

### Fetch strategy (decided after the tests)
- ~~Single title~~ (reversed by user, same day).
- **D (user)**: **LLM title variants are back**: one `title_only` search per variant (cap ~3, the original role always included), `sort_by=date`, deduped across variants. Evidence: call #3 found "Insights Analyst", "Digital Analytics Analyst" synonyms that a single-title search misses.
- **P**: The page cap applies to the whole run across all variants (e.g. 6 pages total). The original role's pages are fetched first, then variants, so the core search is never starved by synonyms.
- **D (user)**: **Fetch every result possible**: paginate until `count` is exhausted (50/page).
- **D (user)**: Analyse in **batches** (via `Send`) to stay under the context window.
- **P**: Safety cap on pages per run (e.g. 6 pages = 300 postings, which still exercises the >200 batching path), since large markets can have counts of 700+. Hitting the cap is stated in the run notes ("fetched 300 of 740").
- **P**: `broaden` options, in order: add a variant not yet searched → widen location (city → state → country) → extend `max_days_old` (30 → 60). At most 2 retries.
- **P**: `plan_search`: the LLM normalises the clarified title AND proposes 2–3 variants; Python validates, caps, and computes the call estimate.

- **D**: **Family filter** in `collect_postings`: every deduped posting is classified relative to the requested role:
  - **core** (the role, incl. hybrids like "Analyst - Data Engineer"): counts toward demand + skills + pay
  - **sibling** (neighbouring role, e.g. Business Systems Analyst, Data Governance Analyst): counts toward demand only, shown as "+N adjacent roles"
  - **other** (different job matched by wording, e.g. BI Analyst in a BA search): dropped, count reported
  - Method: Clef `choice` per posting (requested role + title + snippet). Fallback when Clef is uncertain/unavailable: role phrase in order in the title → core, otherwise sibling (never drops).
  - The brief states the split, e.g. "132 postings: 96 core, 28 adjacent, 8 excluded; skills and pay from the 96 core."

- **D**: Synonym titles do exist in the market ("Insights Analyst", "Digital Analytics Analyst"), which confirms the value of LLM title variants.

## Salary when few or none are disclosed
- **D (user)**: When salaries are few or absent, the LLM provides an **approximate range**, plus an analysis observation that pay is rarely mentioned.
- **P**: Three tiers by core disclosed count: ≥8 → computed median/IQR (`basis=postings`); 1–7 → raw values + LLM band anchored on them (`model_estimate_anchored`); 0 → LLM band (`model_estimate`). Estimates are always Low confidence and visibly labelled "model knowledge, not from postings"; never fed into computed stats.
- **P**: Python sanity checks on the estimate (low<high, plausible width, anchors inside or near the band; otherwise widen + note). Adzuna `mean` optionally shown as a labelled reference only.

## Frontend & deployment
- **D**: A proper frontend (not Streamlit), deployed (user suggests Vercel).
- **P**: Vercel serverless functions are stateless and time-limited, so a LangGraph run with interrupts + in-memory checkpointer cannot live there reliably.
- **P**: Proposed split: Next.js frontend on Vercel + Python FastAPI backend (LangGraph) on a persistent host (Render/Railway/Fly). SSE for node-progress streaming.
- **D**: Backend hosted on **Render** (free tier). Frontend (Next.js) on **Vercel**.
- **P**: Render free tier sleeps when idle (~50s cold start); warm it before a demo. Its disk is ephemeral, so the response cache and any SQLite checkpoints reset on redeploy/restart. Raw Adzuna recordings are NOT committed (Adzuna terms), so replay data must be re-recorded on the server or the app must run in `live` mode.
- **P**: Checkpointer: MemorySaver works on a single persistent instance, but restarts lose paused runs. Consider SqliteSaver/Postgres if time allows.

## Brief judgement rules
- **D**: The hiring-outlook **verdict is demand-only**, computed by a deterministic Python scoring rule from: posting volume, freshness (share posted ≤14 days), distinct-employer breadth, pay signal. The LLM writes only the one-line reason.
- **D**: An optional **labelled context line** may add LLM general knowledge about talent supply. It is tagged "model knowledge, not from postings, low confidence" and never changes the verdict.
- **D**: The brief states the limitation that candidate supply is not measured.
- **P**: Thin evidence: the outlook defaults to "Competitive" with Low confidence.
- **P**: Confidence tags are computed in Python from `n` (postings behind the insight); the LLM cannot raise them:
  - Volume/employers: High n≥30, Medium 10–29, Low <10
  - Salary: High ≥20 disclosed salaries + tight IQR, Medium 8–19 or wide spread, Low <8
  - Skill: High n≥30 and ≥25% share, Medium 10–29 or 10–25% share, Low <10
  - Rationale (README): below ~10 postings, one employer posting multiple ads can swing results.
- **P**: Skill merging: the fast LLM extracts canonical skill names per posting; Python counts once per posting; an alias dictionary catches leftovers.

## Extras
- **D**: Build all of them: fallback model, parallel batch analysis via `Send`, plan-approval pause (2nd interrupt, protects the API budget), long-term memory `Store` (user preferences).
- **D**: Plan is goal-focused (outcomes + acceptance criteria), not day-by-day.

## Clarify decision: System One model (user idea, under discussion)
- **P**: Use a **System One / decision model** (e.g. TypeSafe Jev, launched Sep 2026) as the fast "System 1" pause decider. It scores predefined options with calibrated probabilities instead of generating text.
- **P**: Role check: score the role against a fixed list of occupation families. If the top probability is ≥ θ, the role is clear. Otherwise pause, and the top-k families become the clarify-form options.
- **P**: Region check: score granularity options (city / metro / state / country) similarly.
- **P**: The gray zone or an unavailable decision model escalates to "System 2" (the Gemini reasoning model with structured `ClarityAssessment`). The decision stays in the graph as a conditional edge on the score.
- **P**: Behind a `ClarityScorer` interface (`DecisionModelScorer`, `LLMScorer`), so the pipeline works without Jev access.
- **O**: Jev access: no confirmed free tier, waitlist; reachable via OpenRouter / ngrok / Requesty (OpenAI-compatible, no tools/streaming). Need to verify access and how probabilities are returned before committing.
- **P**: Preferred System 1 = **Cloudflare Clef** (open-weight decision model on Workers AI, launched Oct 1, 2026; Apache 2.0 on Hugging Face; Jev-API compatible):
  - Models `@cf/cloudflare/clef-flash` (9B, ~40ms vendor median; default) and `@cf/cloudflare/clef` (27B, more accurate).
  - Plain REST: `POST https://api.cloudflare.com/client/v4/accounts/{ACCOUNT_ID}/ai/run/@cf/cloudflare/clef-flash`, Bearer token. Read `result.answers`.
  - Request: `state` (our request) + `questions` (1–64) of type `noul` (yes/no prob), `choice` (options + per-option probabilities + confidence), `score` (ordered levels).
  - Free: 10,000 Neurons/day (clef-flash ≈ 3,455 Neurons per M input tokens, so plenty); output tokens free. Zero data retention.
  - No LangChain integration, so wrap it in a small client / LangChain `Runnable` behind `ClarityScorer`.
  - Calibration claimed (Brier loss), no published metrics. Tune θ on our own labelled set.
  - Needs `CLOUDFLARE_ACCOUNT_ID` + `CLOUDFLARE_API_TOKEN` in `.env`.
- **P**: Division of labour: **System 1 (Clef) decides whether to pause; System 2 (Gemini) writes the question wording.** Role options come from Clef's top-k family probabilities.
- **O**: θ value and the occupation-family list (e.g. O*NET major groups vs a curated list).

## Open questions

## Live-run decisions (2026-12-13, after the first real runs)
- **D**: Gemini `gemini-3.1-flash-lite` for reasoning, fast and fallback (user choice; `gemini-2.5-*` is 404 for new keys). With one model, the "fallback" is the same model, so a model outage is not covered; swap `FALLBACK_MODEL` for another provider to get real redundancy.
- **D**: Clef default = `@cf/cloudflare/clef` (27B). Measured: `cf-ai-neurons` response header = 2.7 (flash) vs 17.2 (27B) per clarity call; labelled set 14/15 (flash) vs 15/15 (27B), θ flat between 0.55 and 0.85, kept at 0.75. Tuned on the same 15 cases the wording was iterated on: optimistic, no held-out set.
- **D**: Family filter = rules first (approved title contiguous in the posting title → core), Clef only for the rest and only from the title. Reason: description snippets are mostly boilerplate and made Clef inconsistent for identical titles.
- **D**: Skill evidence is reported as coverage (`postings_stating_skills` of core). Measured: 22/51 (Bangalore) and 68/160 (Austin) postings state any skill in their 500-char snippet.
- **D**: When the fetch is capped the sample is the newest N, so recency is dropped from the outlook (neutral 0.5) and from the facts.
- **D**: Hiring-outlook reason is built in Python from the same numbers as the verdict (LLM prose claimed a supply relationship we do not measure).
- **D**: Pay concentration (one employer ≥25% of disclosed salaries, only when ≥8 salaries) lowers pay confidence to medium and adds a data limitation.
- **D**: The brief names the role actually searched (plan title), not the raw request word.
- Adzuna budget: 12 of 25 used on 2026-12-13 (5 API-behaviour tests + 3 for sample 1 + 4 for sample 2). 13 left; keep >=10 for live demos, so no more recording without a reason.

## Outlook rule v2 (2026-12-13, after a nationwide Data Analyst run came out "Hard to fill, high confidence")
- **Problem (measured):** the v1 score was `0.4*min(core/100,1) + 0.25*recency + 0.25*employer breadth + 0.1*pay`. With >=100 postings and many employers it could not drop below 0.775 (threshold 0.65), so any common role searched nationwide was "Hard to fill"; "Favourable" was nearly unreachable; and confidence came from sample size, not from whether the inference was sound.
- **v2 (implemented, `scout.stats.outlook`):** default **Competitive**. **Hard to fill** needs high demand *for the search scope* (the jobs API's own total matches on a log scale between scope anchors: city 30-400, state 100-1200, country 300-5000) **and** at least two heavy-hiring signals (repeat postings, bulk hiring per employer, a few employers dominating). **Favourable** needs low demand, no signals, a big-enough sample and an uncapped total. Signals are ignored below 25 demand postings. A capped search never yields Favourable (its total is a lower bound). Outlook confidence never exceeds **medium** (supply is not measured) and is **low** when capped or thin. Recency no longer feeds the verdict.
- **Simulated before building** on the recorded Bangalore and Austin runs, the numbers from the user's India report, and four invented markets: v1 gave India "Hard to fill" for any true total; v2 gives Competitive at realistic totals. Bangalore stays Competitive; Austin stays Hard to fill (bulk hiring + concentration).
- **Honest limits:** the scope anchors and signal cut-offs are judgement calls with no ground truth; the signals show heavy hiring more than scarcity (syndication and big employers also produce them). Only supply-side data (applicants per posting, time-to-fill) could settle "hard to fill". The brief now shows the drivers ("Why this level") so a reader can disagree.
- **Not yet done from the review of that India report:** skills clean-up (role-name terms, synonym merge, "AI" as a lead skill), a top-cities line for nationwide searches, and a median-led salary recommendation when the spread is wide.

## Job-board coverage note (2026-12-13)
- **D (user)**: state in the brief that the job board does not carry every Indian opening. Wording is limited to what we observed (modest totals, 4-12% pay disclosure) plus a general "one job board" line for every country; we did not verify Adzuna's coverage against other boards. Implemented as a static data limitation (`STATIC_LIMITS`, plus an India-specific line in `assemble`), so it also appears in the Markdown/JSON.
- **Consequence for the outlook rule:** scope anchors (city 30-400, country 300-5000) are generic; for India the API's totals may read lower than the true market, so "demand" may be understated there. Untested; flagged rather than adjusted.
