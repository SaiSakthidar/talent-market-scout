# Samples

Two real runs against the live Adzuna API (14 Dec 2026). Each folder has the brief as JSON and Markdown, plus a
transcript of what the agent asked and what it was told.

| Folder | Request | What it shows |
|---|---|---|
| [`software-developer-austin`](software-developer-austin/brief.md) | "Software Developer", Austin, US | A clear request: no clarify pause, straight to the plan. Outlook: Hard to fill. |
| [`tech-uk`](tech-uk/brief.md) | "Tech", whole UK | A vague request: the agent asks which field "Tech" means (answer: Software Engineering). Outlook: Competitive. |

To reproduce (live results will differ as postings change):

```bash
cd backend
uv run python -m scout run --role "Software Developer" --country us --region Austin --auto-approve --out ../samples/software-developer-austin
uv run python -m scout run --role "Tech" --country gb --out ../samples/tech-uk
```

The web app lists any `samples/<name>/brief.json` it finds and shows the first one as the sample bulletin.
