# Talent Market Scout: write-up

An agent that turns a hiring request (role, location) into an evidence-backed market brief: demand, pay, skills and a hiring outlook, with every number traceable to real job postings.

## Architecture

A LangGraph `StateGraph` with **12 nodes in four phases** (understand, plan, gather, report) over one typed state (`ScoutState`: request, clarity result, Q&A log, search plan, tool-calling messages, postings, counts, batch results, stats, brief, notes). Three conditional edges carry the decisions: clarify-or-skip, tool-loop continue/stop, and enough-postings-or-broaden (at most twice).

One rule shapes every node: **the LLM does language work only.** Decisions come from a decision model or rules, and every figure is computed in Python.

- **Understand.** A decision model (Cloudflare Clef) returns probabilities for the role's occupation family and the location's scope; a threshold decides whether to pause. Gemini only words the questions, and decides if the model is down.
- **Plan.** Python builds the search; the LLM proposes a clean title plus two synonyms.
- **Gather.** The model drives a `search_jobs` tool (title-only, newest first, pagination from the API's `count`). Postings are cleaned, deduplicated and labelled core, adjacent or excluded: exact title matches by rule, the fuzzy rest by the decision model.
- **Report.** Core postings go through `Send` in batches of 50 for skill extraction; Python computes volume, pay, skills, confidence and outlook; a grounding check rejects any number in the LLM's text that isn't in the computed facts.

A FastAPI layer streams runs over Server-Sent Events to a Next.js app (light and dark themes; the brief prints to a two-page PDF). 129 offline tests use fakes for the LLM, Clef and the jobs API.

## Human-in-the-loop

Two pauses, each in **its own node**: a resumed node re-runs from its start, so an LLM call inside a pausing node could change what the user just approved.

1. **Clarify.** `interrupt()` fires only when Clef's probabilities are low or the location spans a state or country. Answers join the state and the check re-runs; a vague answer is re-asked once, then assumptions are recorded.
2. **Approve the plan.** The user can edit titles, location and window before anything is fetched.

Both resume with `Command(resume=...)` on the same `thread_id` through a checkpointer.

## Failure modes

- **Skills are thin.** The API cuts descriptions at 500 characters; only 40 to 60% of postings state any skill, so counts understate demand.
- **My first outlook rule was wrong.** A real nationwide run came out "Hard to fill, high confidence": for any broad search with 100+ postings the score could not fall below 0.775, and "Favourable" was nearly unreachable. The replacement needs high demand *for the search scope* plus two heavy-hiring signals, with confidence capped at medium. Its thresholds are judgement calls, and the signals show heavy hiring more than scarcity.
- **Deduplication is heuristic.** Reading real output exposed two bugs (search overlap counted as reposts; the same requisition in different cities merged). The second fix is not yet checked against the run that exposed it.
- **Pay is mostly missing** (2 to 26% of postings), so many bands are labelled model estimates, and those vary between runs. Coverage of India looks thin; the brief says counts are a sample of the market.
- **Quality is checked by hand.** Tests run on fakes; live Gemini and Clef behaviour was checked on a few real runs. My Clef threshold was tuned on 15 cases that I also used to word its question, so 15 of 15 is optimistic.
- **State is in memory:** a restart loses paused runs, and the backend must be one process.

## What's next

Persistent checkpointer and store (Postgres); a relative-demand baseline (one extra "all jobs in this scope" call) instead of guessed ranges; a skill ontology that merges synonyms; a top-cities view for national searches; a held-out evaluation set for the clarity threshold and family filter; supply-side signals if a source offers them; a second job source for cross-checking.
