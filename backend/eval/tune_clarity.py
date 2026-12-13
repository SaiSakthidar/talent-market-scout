"""Tune the clarity threshold θ on the labelled set using the live decision model (Clef).

Needs CLOUDFLARE_ACCOUNT_ID / CLOUDFLARE_API_TOKEN in .env. Answers are cached in
eval/clarity_answers.json so the offline test (tests/test_clarity_cases.py) can replay them.

    uv run python eval/tune_clarity.py
"""
import json
from pathlib import Path

from scout.clarity import build_clarity_questions, clef_state, decide, scores_from_answers
from scout.clef import ClefClient
from scout.config import get_settings
from scout.schemas import HiringRequest

HERE = Path(__file__).parent
CASES = json.loads((HERE / "clarity_cases.json").read_text())
CACHE = HERE / f"clarity_answers.{get_settings().CLEF_MODEL.split('/')[-1]}.json"  # one cache per Clef model


def main() -> None:
    s = get_settings()
    cache = json.loads(CACHE.read_text()) if CACHE.exists() else {}
    client = ClefClient(s.CLOUDFLARE_ACCOUNT_ID, s.CLOUDFLARE_API_TOKEN, s.CLEF_MODEL)
    for c in CASES:
        key = f"{c['role']}|{c['country']}|{c['region']}"
        if key in cache:
            continue
        req = HiringRequest(role=c["role"], country=c["country"], region=c["region"] or None)
        cache[key] = client.decide(clef_state(req), build_clarity_questions(bool(c["region"])))
    CACHE.write_text(json.dumps(cache, indent=1))

    best = (0.0, -1.0, 0)
    print("theta  accuracy(non-gray)  gray   (gray escalates to the LLM in the graph and is not scored)")
    for theta in [round(0.55 + 0.05 * i, 2) for i in range(8)]:
        ok = gray = 0
        for c in CASES:
            sc = scores_from_answers(cache[f"{c['role']}|{c['country']}|{c['region']}"])
            d, _ = decide(sc, c["region"] or None, theta, min(s.GRAY_LOW, theta))
            if d == "gray":
                gray += 1
                continue
            ok += (d == "unclear") == (c["expected"] == "unclear")
        scored = len(CASES) - gray
        acc = ok / scored if scored else 0.0
        print(f"{theta:.2f}   {acc:.2f} ({ok}/{scored})        {gray}")
        if acc >= best[1]:  # ties go to the higher θ (ask more)
            best = (theta, acc, gray)
    print(f"\nbest θ = {best[0]} (accuracy {best[1]:.2f}, {best[2]} gray) → set THETA={best[0]} in config/.env")


if __name__ == "__main__":
    main()
