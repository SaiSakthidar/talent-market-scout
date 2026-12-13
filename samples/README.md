# Samples

Sample briefs (JSON, Markdown and the questions the agent asked) are generated with the CLI and are not committed to
this repository yet:

```bash
cd backend
uv run python -m scout run --role "Data Analyst" --country in --region Bangalore --out ../samples/data-analyst-bangalore
uv run python -m scout run --role "Engineer" --country us --region Texas --out ../samples/engineer-texas
```

The web app lists any `samples/<name>/brief.json` it finds and shows the first one as the sample bulletin.
