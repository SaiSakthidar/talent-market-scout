# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Stack
Confirmed in earlier design rounds: Next.js (React, TypeScript) frontend; Python FastAPI backend running the existing LangGraph agent, streamed over Server-Sent Events; both packaged with Docker (a compose file runs the pair locally). Vercel (frontend) and Render (backend) remain the intended deploy targets.

## Users
Primary: a customer success manager (CSM) at a hiring-advertising company, preparing for a client call. They run one role in one location at a time, usually with minutes to spare, and need a market brief they can hand to the client. Secondary: a reviewer who watches the agent run live on a role of their choosing, so the process (phases, the two pauses, evidence) must be legible at a glance.

## Product Purpose
Turn a hiring request (role, location, optional details) into an evidence-backed talent market brief: how many jobs are open, what they pay, which skills employers ask for, and how hard the role will be to hire. Today a CSM does this by hand in hours with no traceable evidence. Success: a brief a CSM would hand to a client without re-checking, produced in about a minute, where every number traces to real job postings.

## Positioning
Unlike a chat assistant or a salary database, every figure comes from fetched postings and is computed in code, each insight carries a confidence tag with the number of postings behind it, and anything that comes from model knowledge instead of postings is labelled as such. The agent pauses to ask the user only when the request is genuinely ambiguous, and asks approval of the search plan before spending API calls.

## Operating Context
- A run has four phases: understand (intake, clarity check, optional clarifying questions), plan (search plan the user can approve or edit), gather (search tool calls, dedupe, relevance labelling), report (analysis and brief). Typical run is 30-90 seconds.
- Two human-in-the-loop pauses: clarifying questions (1-3, with options plus free text) and plan approval (titles, location, window, minimum API calls; editable).
- The result is a structured brief (summary, insights with confidence and n, recommendations with a salary band and its basis, hiring outlook with a one-line reason, run notes) available as JSON and Markdown. It must also work as a printable/PDF client document.
- Job data comes from the Adzuna API with a small monthly call budget, so the UI should make call cost visible (minimum calls in the plan, calls used in run notes).

## Capabilities and Constraints
- Input is a structured form: role (free text), country (one of in, us, gb, au, ca, de), optional city/region, seniority, work mode, currency.
- Salary band `basis` is one of: computed from postings, model estimate anchored on a few disclosed postings, or model estimate. Estimates must be visibly labelled "model knowledge, not from postings".
- Hiring outlook is exactly one of Favourable, Competitive, Hard to fill, always with its one-line reason and the note that candidate supply is not measured. Confidence tags are High, Medium, Low.
- Postings are split into core (the role), adjacent (neighbouring roles) and excluded; skills and pay use core only.
- Terminology to keep: "core / adjacent postings", "demand postings", "disclosed pay", "model estimate", "run notes".
- Backend is stateful per run via a checkpointed thread id; a run can be resumed after a pause. Free-tier hosting can cold-start, so a loading state for the first request is needed.
- Job data credit "The Adzuna API" must appear on the brief.

## Brand Commitments
Own neutral product name: "Talent Market Scout". No third-party names, logos or colours; the app must not read as another company's product.

## Evidence on Hand
Two real sample briefs were produced locally (JSON, Markdown, transcript); they are not part of this repository. No customer logos, testimonials, or usage numbers exist; do not invent any.

## Product Principles
1. Show the evidence. Every number sits next to the count of postings behind it; estimates and model knowledge are labelled as such.
2. The agent's process is part of the product: phases, the two pauses and the plan are visible, not hidden behind a spinner.
3. Ask only when it matters, and make answering effortless (options first, free text second).
4. The brief is a client document first: it must read well on screen and print cleanly to PDF.
5. Be honest about thin data: low confidence and sparse pay are stated plainly, never dressed up.

## Accessibility & Inclusion
Keyboard-operable forms and pauses; visible focus; status changes announced to assistive tech (live progress); colour is never the only carrier of confidence or outlook; respects reduced-motion; target WCAG 2.2 AA contrast.
