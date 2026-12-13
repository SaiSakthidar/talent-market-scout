# Talent Market Scout: write-up

The agent turns a hiring request (role, location) into a market brief covering demand, pay, skills and a hiring outlook. Every number traces back to real job postings, and anything that does not is labelled as model knowledge.

## Architecture

The agent is a LangGraph `StateGraph` with 12 nodes in four phases over one typed state, `ScoutState`. I held to one rule in every node: the LLM does language work only. A decision model or plain rules make the decisions, and Python computes every figure.

![The agent graph: 12 nodes, two pauses, three routing decisions](images/agent-graph.png)

- Understand: a decision model (Cloudflare Clef) returns probabilities for the role's occupation family and the location's scope, and a threshold decides whether to pause. Gemini only words the questions, and it makes the call if the model is down.
- Plan: Python builds the search, and the LLM proposes a clean title plus two synonyms.
- Gather: the model drives a `search_jobs` tool (title-only, newest first, paginating from the API's `count`). Postings are cleaned, deduplicated and labelled core, adjacent or excluded.
- Report: core postings go through `Send` in batches of 50 for skill extraction. Python computes the figures, and a grounding check rejects any number in the LLM's text that is not in them.

A FastAPI layer streams runs over Server-Sent Events to a Next.js app with light and dark themes. The brief prints as a two-page PDF. 129 offline tests use fakes for the LLM, Clef and the jobs API.

## Human-in-the-loop

There are two pauses, and each lives in its own node. A resumed node re-runs from its start, so an LLM call inside a pausing node could change what the user just approved.

1. Clarify: `interrupt()` fires only when Clef's probabilities are low or the location covers a state or a country. The answers join the state and the check runs again. If an answer is vague, the agent asks once more, then records its assumptions.
2. Approve the plan: the user can edit titles, location and window before anything is fetched.

Both resume with `Command(resume=...)` on the same `thread_id` through a checkpointer.

## Failure modes

Most of what the agent gets wrong comes from thin data, and some of it comes from my own choices.

- Pay is the weakest output. Only 2 to 26% of postings state pay, so most salary bands are model estimates. They are labelled, but they shift between runs (₹10L to ₹45L on one run and ₹10L to ₹35L on the next, for the same search) and are often too wide to act on.
- Skill advice is shaky. Descriptions are cut at 500 characters, and only 40 to 60% of postings state any skill. I also don't merge synonyms yet ("AI" and "Artificial Intelligence" count separately), and terms that just restate the role, such as "Data Analysis" for a data analyst, show up as skills.
- The hiring outlook can't be checked. There is no supply data, so the verdict is inferred from demand signals with thresholds I chose. My first rule judged volume in absolute terms, so any broad search with 100 or more postings came out "Hard to fill" with high confidence, and I only caught it by reading a real run. The current rule judges demand against the search area, caps confidence at medium, and asks for more evidence than the brief's own definition of "Hard to fill" requires.
- Market size is a sample. Everything comes from one job board, its coverage of India looks thin, and a national search reviews only the newest few hundred postings (204 of 4,899 for software engineers in India).

## What's next

I would add a persistent checkpointer and store (Postgres), and replace the guessed demand ranges with a relative baseline from one extra "all jobs in this scope" call. After that: a skill ontology that merges synonyms, a top-cities view for national searches, a held-out evaluation set for the clarity threshold and the family filter, supply-side signals if any source offers them, and a second job source for cross-checking.
