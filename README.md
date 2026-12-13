# Talent Market Scout Agent

A human-in-the-loop **LangGraph** agent that turns a hiring request (role + location) into an
evidence-backed **talent market brief**: how many jobs are open, what they pay, which skills employers
ask for, and how hard the role will be to hire. Every number is computed in Python from real job
postings (Adzuna); the LLM only does language work.

> Status: complete and exercised live on Gemini (`gemini-3.1-flash-lite`), Cloudflare Clef and Adzuna.
> Sample briefs are not included in this repository (see `samples/README.md`);
> 129 offline tests pass with no keys.

## Architecture

![How the pieces fit: browser, Next.js, FastAPI, the LangGraph agent and its external services](docs/images/system-architecture.png)

The browser talks to a Next.js app, which starts and resumes runs through FastAPI and receives the agent's progress
as Server-Sent Events. The agent is a LangGraph `StateGraph`. One rule holds in every node: the LLM does language
work only. A decision model (Cloudflare Clef) or plain rules make the decisions, and Python computes every figure.

![The agent graph: 12 nodes, two pauses, three routing decisions](docs/images/agent-graph.png)

* Two `interrupt()` pauses, each in its own node, resumed with `Command(resume=...)` on the same `thread_id`
  through a checkpointer. A resumed node re-runs from its start, so a pause inside an LLM node could change what the
  user just approved.
* Tool calling: the jobs API is a LangChain `@tool` bound to the model, which chooses the searches and the pages.
* Structured output: every LLM step returns a Pydantic model; the brief itself is assembled in Python.
* Long-term memory: a LangGraph `Store` remembers the currency and seniority a user explicitly chose.
* Model-agnostic: models are `provider:model` strings in `.env` (`init_chat_model`), with a fallback model on
  every structured call.

### Nodes

| Node | Kind | What it does |
|---|---|---|
| `intake` | Python | Validates the form, picks the currency (a saved choice, else the country's), and loads saved preferences from the Store. |
| `assess_clarity` | Decision model, then LLM | Clef scores role family, role specificity and location scope. Clear scores skip the pause. Unclear scores go to Gemini to word at most three questions. A borderline score, or Clef being down, hands the whole judgement to Gemini, and a one-word generic role is caught by a simple rule if both fail. |
| `ask_user` | Pause 1 | `interrupt()` with the questions. Answers are keyed by field, not by the ids the LLM invented. |
| `plan_search` | Python plus a narrow LLM call | The LLM proposes a clean title and synonyms. Python dedupes them, puts the clarified title first and caps the list at three. |
| `approve_plan` | Pause 2 | `interrupt()` with the plan. Edits are validated: an empty title list restores the original, and a blank location means country-wide. |
| `search_agent` | LLM with tools | Decides which `search_jobs` calls to make. Code removes repeated queries and pages past the last result, pins the country to the plan's, and trims calls to the budget. |
| `tools` | Tool node | Cache, then a 5-per-minute rate limiter, then the jobs API, with retries after 1, 2 and 4 seconds. A failure comes back as a structured error, not an exception. |
| `collect_postings` | Python plus the decision model | Parses, cleans text, deduplicates and labels postings core, adjacent or excluded. |
| `broaden` | Python | Tries, in order: an unsearched title variant, a wider location (city, then state, then country), a 60-day window. At most two retries. |
| `analyse_batch` | LLM (fast), parallel | One call per batch of 50 core postings, at most three at once. Extracts skills per posting. A failed batch becomes an empty result plus a note. |
| `aggregate` | Python | Computes every figure, the confidence tags and the outlook. Asks for a model salary estimate only when too few salaries are disclosed. |
| `write_brief` | LLM plus validator | The LLM writes the prose. Python assembles the brief, so confidence, counts and salary come from the computed stats and never from the draft. |

### State and routing

`ScoutState` is a typed dict. Lists that several nodes write to use reducers, so parallel branches merge instead of overwriting.

| Field | Why it exists |
|---|---|
| `request`, `user_id`, `explicit_prefs` | The form input, who is asking, and which preferences the user actually chose (a currency filled in from the country is never saved as a preference). |
| `clarity`, `qa_log`, `clarify_rounds` | The clarity decision and scores, the questions with their answers (appended), and how many pauses have been used (capped at two). |
| `plan`, `attempts` | The approved search plan, and how many times the search has been broadened. |
| `messages` | The tool-calling conversation, with a message reducer. |
| `api_calls`, `counts`, `pages`, `consumed_tool_calls` | Calls spent against the budget, the API's own total matches per query, pages fetched per query, and which tool results have already been parsed. |
| `postings`, `duplicates_merged`, `reposts_merged` | Deduplicated postings tagged core, adjacent or excluded, and how many merges were search overlap versus real reposts. |
| `batch_results` | Skill extraction results from the parallel batches (appended). |
| `stats`, `brief`, `brief_md`, `notes` | The computed figures, the structured brief, its Markdown, and assumptions and errors (appended) that end up in the run notes. |

Three routing functions are pure and unit-tested. `route_clarity` goes to planning when the request is clear or two rounds are used. `route_tools` keeps calling tools while the last message has calls. `route_enough` broadens when fewer than 25 core postings exist and a retry and budget remain, sends one `Send` per batch of 50 core postings otherwise, and handles the two empty cases.

### How the numbers are computed

- Postings: the same ad returned by two title searches merges by id. A repost merges only if company, title and city match and the descriptions are at least 90% similar. The merge keeps any real salary and the earliest date.
- Core versus adjacent: a posting whose title contains an approved search title is core by rule. The decision model sees only the remaining titles, and only the title, because description snippets are mostly company boilerplate.
- Pay: hourly and monthly figures are annualised by magnitude, and salaries the job board marks as its own prediction are excluded. With 8 or more disclosed salaries the brief shows the median and the middle 50%. With 1 to 7 it shows a model estimate anchored on them, and with none a plain estimate. Estimates are labelled and never mixed into computed figures.
- Confidence: a finding is high from 30 postings, medium from 10, low below that. Pay confidence drops to medium if one employer supplies a quarter or more of the disclosed salaries.
- Outlook: demand is the API's total matches on a log scale between a quiet and a busy level for the search scope (city 30 to 400, state 100 to 1,200, nationwide 300 to 5,000). Three signals count as heavy hiring: reposts, openings per employer, and the five largest employers' share. "Hard to fill" needs high demand and at least two signals. "Favourable" needs low demand, no signals, an uncut search and at least 25 postings. Everything else is "Competitive", and confidence never rises above medium.
- Grounding: the LLM's prose is checked against the computed facts, with units. A number followed by `%` must match a percentage in the facts, and one followed by "days" must match a window. A failed check gets one retry with feedback, then a plain template text.

The diagrams are drawn in [`docs/diagrams/architecture.html`](docs/diagrams/architecture.html) with rough.js
(MIT, vendored) and exported as PNG. More reasoning is in the decision log [`docs/assumptions.md`](docs/assumptions.md)
and the short [`docs/writeup.md`](docs/writeup.md).

## Setup

```bash
cd backend
uv sync
cp ../.env.example ../.env      # then fill in the keys
```

Models default to `google_genai:gemini-3.1-flash-lite` for every role (reasoning, fast and fallback); point
`REASONING_MODEL`, `FAST_MODEL` and `FALLBACK_MODEL` at another provider's `provider:model` string to switch.
The retired `gemini-2.5-*` names return 404 for new API keys.

| Key | Used for |
|---|---|
| `adzuna_id`, `adzuna_key` | job postings ([developer.adzuna.com](https://developer.adzuna.com), free) |
| `GOOGLE_API_KEY` (or the key of whichever provider you set in `*_MODEL`) | LLM steps |
| `CLOUDFLARE_ACCOUNT_ID`, `CLOUDFLARE_API_TOKEN` (alias `CLOUDFLARE_WORKER_API_TOKEN`) | Clef decision model (Workers AI free tier; create the token from the "Workers AI" API token template). Optional: without it the LLM decides |

`JOBS_MODE` (default `live`): `live` calls Adzuna and caches responses in `backend/.cache`; `record` is
live plus saving responses to `data/recordings/`; `replay` is offline and only serves what you recorded
earlier (the recordings are gitignored, so a fresh clone has none; use `live` first).

## Run

```bash
uv run python -m scout run --role "Data Analyst" --country in --region Bangalore --out ../samples/data-analyst-bangalore
uv run python -m scout run --role "Engineer" --country us --region Texas       # triggers the clarify pause
uv run python -m scout graph                                                    # print the graph as Mermaid
```

Add `--auto-approve` / `--answers '{"role":"Software engineering","region":"Austin"}'` for non-interactive runs.

## Web app

A Next.js frontend (`frontend/`) over a FastAPI backend (`backend/src/scout/api.py`) that streams the graph's
progress as Server-Sent Events. The UI shows the four-stage scan cycle live, takes the two pauses as full-stage
forms (clarifying questions, then the search plan with editable titles, location and window), and ends in the
brief as a designed document: outlook warning band, evidence table with confidence meters, pay chart (every
disclosed salary as a dot; estimates hatched and labelled), skills, core/adjacent split, run notes. **Print or
save as PDF** produces a two-page A4 client document; JSON and Markdown download from the same screen.

```bash
# terminal 1: API (one worker; paused runs live in this process's memory)
cd backend && uv run uvicorn scout.api:app --port 8000
# terminal 2: UI (proxies /api to http://localhost:8000; set BACKEND_URL to change)
cd frontend && npm install && npm run dev        # http://localhost:3000
```

API: `POST /api/runs` (start; SSE), `POST /api/runs/{thread_id}/resume` (answer a pause; SSE), `GET /api/health`,
`/api/config`, `/api/samples`. Interactive docs at `/docs`.

## Docker

```bash
cp .env.example .env            # fill in the keys
docker compose up --build       # UI http://localhost:3000, API http://localhost:8000/docs
```

The compose file builds both images, passes `.env` to the backend at runtime (nothing secret is baked into an
image), and keeps cached Adzuna responses in a named volume. `JOBS_MODE=replay docker compose up` runs offline
against recordings you made earlier (uncomment the `data/recordings` volume in `docker-compose.yml`). Deploying: the frontend on Vercel with `NEXT_PUBLIC_API_URL` pointing at the
backend (set `CORS_ORIGINS` there), or both on any container host. Note the backend must stay a single process.

## Tests

```bash
uv run pytest -q     # offline: fakes for the LLM, Clef and Adzuna; no keys, no cost
```

Covers the data rules (dedupe of reposts, salary tiers, confidence, outlook), the Adzuna client (retry,
rate limit, cache), routing, both pauses and resume on the same thread, batching (>200 postings),
and the edge cases below.

## What the live runs taught us (kept in the design)

About the jobs API itself, from a handful of live calls spent on behaviour the documentation did not settle:

* A keyword search matched descriptions as well as titles: only about a quarter of 50 results for "data analyst" were data analyst roles. A title-only search raised that to roughly two thirds or more, with every result containing both words, and lost no relevant ad.
* There is no OR across titles. The only OR operator also searches descriptions, and one such query returned 740 matches at about 24% relevance. So the agent makes one search per title.
* Pages are capped at 50 results; asking for 100 silently returns 50.
* The same ad can appear under a new id with a near-identical description, and sometimes only one copy carries the salary.
* Pay is rarely stated: 2 to 12% of Indian postings and 26% in the Austin run. None of the 200-plus results was flagged as a predicted salary.
* Descriptions are cut at exactly 500 characters and contain encoding debris, which the parser cleans.

About the agent:

* **Clef beats its small sibling here:** on a 15-case labelled set the 27B `@cf/cloudflare/clef` got 15/15
  against 14/15 for `clef-flash`, with a much wider gap between "specific" and "generic" roles. It costs
  about 17 Neurons per clarity call (free tier: 10,000/day). Caveat: I tuned the question wording on the same
  15 cases, so treat this as a smoke test, not a benchmark.
* **Rules first, decision model for the fuzzy rest:** feeding Clef description snippets (mostly company
  boilerplate) made it label plain "Data Analyst" postings as adjacent. Now an approved title in the posting
  title is always core, and Clef only sees the remaining titles, title only.
* **Skills are thin by construction:** only ~40% of 500-character snippets state any skill, so the brief shows
  "skills stated in N of M postings" instead of treating a skill in 4 postings as a finding.
* **Capped fetches are newest-first,** so recency is excluded from the outlook when not every posting was fetched.
* **One employer can dominate pay** (checked once there are enough salaries to compute stats).

## Edge cases handled

| Case | Behaviour |
|---|---|
| >200 postings | paged fetch (50/page, run-wide page cap), parallel batches, merged stats; run notes show Adzuna's total match count next to the number fetched and flag when the cap was hit |
| Niche role / few postings | broaden (new title variant → wider location → 60 days), at most twice, then continue and say so |
| Zero postings | insufficient-data brief (Competitive, low confidence), no model claims |
| Vague role/answer | asks at most twice, then proceeds with recorded assumptions |
| Missing / mixed salaries | hourly/monthly annualised; predicted salaries excluded; <8 disclosed → no median, raw ranges + a labelled model estimate; "pay disclosed in X%" insight |
| API rate limit / timeout / 5xx | backoff + retry, then a structured error the agent reports; brief built from what was fetched |
| Malformed LLM output | retry, fallback model, then template text |

## Known limitations

* All postings come from one job board (Adzuna), so counts describe what is listed there, not the whole market.
  Coverage of India looks thinner (63 Data Analyst matches in Bangalore over 30 days; pay stated in 4-12% of postings), so
  Indian counts are best read as a sample. The brief says so.
* Adzuna descriptions are cut at 500 characters, so skills are under-counted.
* `title_only` search has no synonym expansion; recall depends on LLM title variants (capped at 3).
* Hiring outlook is **demand-side only**; candidate supply is not measured (a labelled model-knowledge
  line may add context but never changes the verdict).
* Pay is rarely disclosed in some markets (4–12% in our Bangalore tests); salary bands then rest on a
  labelled model estimate and are tagged Low confidence.
* `MemorySaver`/`InMemoryStore` reset on restart (a Postgres saver/store is the production answer).
* Clef calibration is claimed by Cloudflare but unpublished; θ is tuned on a 15-case labelled set only.
* Adzuna terms: personal/academic use; commercial use needs an Adzuna licence. Jobs data: The Adzuna API.
