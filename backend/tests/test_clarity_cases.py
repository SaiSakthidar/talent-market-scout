"""Offline replay of the tuned clarity threshold over cached Clef answers (skips until tuned)."""
import json
from pathlib import Path

import pytest

from scout.clarity import decide, scores_from_answers
from scout.config import get_settings

EVAL = Path(__file__).parents[1] / "eval"


CACHE = EVAL / f"clarity_answers.{get_settings().CLEF_MODEL.split('/')[-1]}.json"


@pytest.mark.skipif(not CACHE.exists(), reason="run eval/tune_clarity.py with Clef creds first")
def test_clarity_accuracy_on_labelled_set():
    cases = json.loads((EVAL / "clarity_cases.json").read_text())
    cache = json.loads(CACHE.read_text())
    s = get_settings()
    ok = gray = 0
    for c in cases:
        sc = scores_from_answers(cache[f"{c['role']}|{c['country']}|{c['region']}"])
        d, _ = decide(sc, c["region"] or None, s.THETA, s.GRAY_LOW)
        if d == "gray":  # escalates to the LLM in the graph; not scored here
            gray += 1
            continue
        ok += (d == "unclear") == (c["expected"] == "unclear")
    assert gray <= 3 and ok / (len(cases) - gray) >= 0.85


def test_labelled_set_is_balanced_and_complete():
    cases = json.loads((EVAL / "clarity_cases.json").read_text())
    assert len(cases) >= 15
    unclear = sum(c["expected"] == "unclear" for c in cases)
    assert 5 <= unclear <= len(cases) - 5
