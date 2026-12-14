# Talent Market Scout: write-up

So I built Talent Market Scout, an agent that takes a hiring request (a role and a location) and turns it into a market brief: how many jobs are open, what they pay, which skills employers want, and how hard the role will be to fill. Every number in the brief comes from real job postings. Anything that doesn't is labelled as model knowledge.

## Architecture

It's a LangGraph `StateGraph` with 12 nodes in four phases, all working on one typed state (`ScoutState`). I stuck to one rule in every node: the LLM only does language. A decision model or plain rules make the decisions, and Python computes every figure.

![The agent graph: 12 nodes, two pauses, three routing decisions](images/agent-graph.png)

- Understand: Cloudflare's Clef (a decision model) gives probabilities for the role's occupation family and how wide the location is, and a threshold decides whether to pause. Gemini only writes the questions, and takes over the decision if Clef is down.
- Plan: Python builds the search. The LLM just suggests a clean title plus two synonyms.
- Gather: the model drives a `search_jobs` tool (title-only, newest first, paging based on the API's `count`). Postings get cleaned, deduplicated and labelled core, adjacent or excluded.
- Report: core postings are sent out with `Send` in batches of 50 for skill extraction. Python computes the figures, and a grounding check rejects any number in the LLM's text that isn't one of them.

On top of that there's a FastAPI layer streaming runs over Server-Sent Events to a Next.js app (light and dark themes), and the brief prints as a two-page PDF. 129 offline tests run with fakes for the LLM, Clef and the jobs API.

## Human-in-the-loop

The agent pauses twice, and each pause has its own node. A resumed node re-runs from the start, so if an LLM call sat in the same node as the pause, it could change what the user had just approved.

1. Clarify: `interrupt()` only fires when Clef isn't confident enough or the location covers a whole state or country. The answers go into the state and the check runs again. If an answer is still vague, it asks once more and then writes down what it assumed.
2. Approve the plan: the user can edit the titles, location and time window before anything is fetched.

Both resume with `Command(resume=...)` on the same `thread_id` through a checkpointer.

## Failure modes

Most of what goes wrong comes from thin data. Some of it is down to choices I made.

- Pay is the weakest part. Only 2 to 26% of postings mention pay, so most salary bands end up being model estimates. They're labelled, but they move between runs (₹10L to ₹45L on one run and ₹10L to ₹35L on the next, same search) and are often too wide to be useful.
- Skill advice is shaky. Descriptions are cut at 500 characters and only 40 to 60% of postings state any skill at all. I also don't merge synonyms yet ("AI" and "Artificial Intelligence" are counted separately), and terms that just repeat the role, like "Data Analysis" for a data analyst, show up as skills.
- The hiring outlook can't really be checked. There's no supply data, so the verdict comes from demand signals and thresholds I picked. At first the rule looked at volume in absolute terms. Then I read a real run and realised any broad search with 100+ postings was coming out "Hard to fill" with high confidence. Now the rule compares demand to the size of the search area and caps confidence at medium. It also needs more evidence than the brief's own definition of "Hard to fill" asks for.
- Market size is a sample. It's all one job board, its India coverage looks thin, and a national search only gets through the newest few hundred postings (204 of 4,899 for software engineers in India).

## What's next

First I'd add a persistent checkpointer and store (Postgres), and swap the guessed demand ranges for a relative baseline from one extra "all jobs in this scope" call. After that: a skill ontology that merges synonyms, a top-cities view for national searches, a held-out eval set for the clarity threshold and the family filter, supply-side signals if any source has them, and a second job source to cross-check against.
