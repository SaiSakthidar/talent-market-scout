# Talent Market Scout Agent

A human-in-the-loop **LangGraph** agent that turns a hiring request (role + location) into an
evidence-backed **talent market brief**: how many jobs are open, what they pay, which skills employers
ask for, and how hard the role will be to hire. Every number is computed in Python from real job
postings (Adzuna); the LLM only does language work.

> Status: complete and exercised live on Gemini (`gemini-3.1-flash-lite`), Cloudflare Clef and Adzuna.
> Sample briefs are not included in this repository (see `samples/README.md`);
> 113 offline tests pass with no keys.

## How it works

```
 ① UNDERSTAND                 ② PLAN                    ③ GATHER                                  ④ REPORT
 intake → assess_clarity      plan_search → approve ⏸    search_agent ⇄ tools → collect_postings   analyse_batch ×N → aggregate → write_brief
             │ unclear                                                  │ too few core (≤2 retries)      (Send, parallel)
             ▼                                                          ▼
         ask_user ⏸ ──► assess_clarity                               broaden → search_agent
```

* **12 nodes, 4 phases**, typed state (`src/scout/state.py`), two `interrupt()` pauses resumed with
  `Command(resume=...)` on the same thread (`MemorySaver` checkpointer).
* **Pause 1: clarify.** *System 1* (Cloudflare **Clef**, a decision model) scores the role family and region
  scope and returns calibrated probabilities; a rule on those scores decides whether to pause. *System 2*
  (Gemini) only writes the question wording. If Clef is unavailable, Gemini decides; if both are, a
  tiny heuristic does. The top-3 Clef families become the answer options.
* **Pause 2: approve the search plan** (titles, location, days, minimum API calls) before any call is spent.
* **Tool calling.** The jobs API is a LangChain `@tool` bound to the model; the model chooses pages
  (it reads `count` and fetches the next page only while `count > page*50`).
* **Routing in the graph:** `route_clarity`, `route_tools`, `route_enough` (conditional edges; broaden at most twice).
* **Batches:** core postings are split into batches of 50 and analysed in parallel with the `Send` API.
* **Structured output:** every LLM step returns a Pydantic model; the brief is assembled in Python.
* **Grounding:** numbers in the LLM-written text must appear in the computed facts, otherwise one retry,
  then a template text. Confidence tags and the hiring outlook are computed by rules, not by the LLM.
* **Long-term memory:** a LangGraph `Store` remembers the currency/seniority a user explicitly chose (never
  values merely defaulted from the country). It lives in process memory, so it carries across runs only in a
  long-lived process (the planned API server), not across separate CLI invocations.
* **Model-agnostic:** models are `provider:model` strings in `.env` (`init_chat_model`); a fallback model
  wraps every structured call.

Design rationale and evidence: the decision log [`docs/assumptions.md`](docs/assumptions.md) (includes what five real
Adzuna calls taught us) and the short [`docs/writeup.md`](docs/writeup.md).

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
