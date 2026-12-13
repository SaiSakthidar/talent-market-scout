"""Copy manually saved Adzuna responses into the replay/record cache under their query keys.

Usage: uv run python scripts/seed_recordings.py
(Only needed for the early test calls saved by hand; later recordings are written by JOBS_MODE=record.)
"""
import json
from pathlib import Path

from scout.config import get_settings
from scout.sources.cache import DiskCache, query_key

REC = get_settings().recordings_dir
SEEDS = [  # (file, title, country, where, page)
    ("in_titleonly-data-analyst_bangalore_p1.json", "data analyst", "in", "bangalore", 1),
    ("in_titleonly-business-analyst_bangalore_p1.json", "business analyst", "in", "bangalore", 1),
]
cache = DiskCache(REC)
for fname, title, country, where, page in SEEDS:
    f = Path(REC) / fname
    if not f.exists():
        print("missing", fname)
        continue
    key = query_key(title=title, country=country, where=where, page=page, max_days_old=30)
    cache.put(key, json.loads(f.read_text()))
    print("seeded", fname, "→", key)
