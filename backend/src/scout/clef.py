"""System 1 decision model: Cloudflare Clef on Workers AI (REST, free tier)."""
from __future__ import annotations

from typing import Protocol

import httpx


class DecisionModelError(Exception):
    pass


class DecisionModel(Protocol):
    def decide(self, state: dict, questions: dict[str, dict]) -> dict[str, dict]:
        """Answer typed questions about `state`; returns {question_id: answer}."""
        ...


class ClefClient:
    """Calls `POST /accounts/{id}/ai/run/{model}`; answers carry per-option probabilities."""

    def __init__(self, account_id: str, token: str, model: str, client: httpx.Client | None = None):
        self.account_id, self.token, self.model = account_id, token, model
        self.client = client or httpx.Client(timeout=20)

    def decide(self, state: dict, questions: dict[str, dict]) -> dict[str, dict]:
        url = f"https://api.cloudflare.com/client/v4/accounts/{self.account_id}/ai/run/{self.model}"
        try:
            r = self.client.post(
                url,
                headers={"Authorization": f"Bearer {self.token}"},
                json={"state": state, "questions": questions},
            )
        except httpx.HTTPError as e:
            raise DecisionModelError(f"Clef request failed: {type(e).__name__}") from e
        if r.status_code != 200:
            raise DecisionModelError(f"Clef returned HTTP {r.status_code}")
        try:
            body = r.json()
        except ValueError as e:
            raise DecisionModelError("Clef returned invalid JSON") from e
        if not body.get("success", True):
            raise DecisionModelError(f"Clef error: {body.get('errors')}")
        answers = (body.get("result") or {}).get("answers")
        if not isinstance(answers, dict):
            raise DecisionModelError("Clef response missing answers")
        return answers
