"""Model-agnostic LLM layer. Nodes never import a provider SDK; models come from settings."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Protocol, TypeVar

from dotenv import load_dotenv
from langchain.chat_models import init_chat_model
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.runnables import Runnable, RunnableLambda
from langchain_core.tools import BaseTool
from pydantic import BaseModel

from .config import REPO_ROOT, Settings
from .schemas import (
    QA, BatchSkillsDraft, BriefDraft, ClarifyingQuestion, ClarityAssessment, ClarityScores,
    HiringRequest, Posting, QuestionSet, SalaryEstimate, TitleProposal,
)

PROMPTS = Path(__file__).parent / "prompts"
T = TypeVar("T", bound=BaseModel)


def prompt(name: str) -> str:
    return (PROMPTS / f"{name}.md").read_text()


def _model(spec: str) -> BaseChatModel:
    load_dotenv(REPO_ROOT / ".env")  # provider keys (GOOGLE_API_KEY, OPENAI_API_KEY, ...)
    return init_chat_model(spec, temperature=0)


def get_model(role: str, settings: Settings) -> BaseChatModel:
    return _model(settings.REASONING_MODEL if role == "reasoning" else settings.FAST_MODEL)


def structured(role: str, schema: type[T], settings: Settings) -> Runnable:
    """primary → (retry with backoff) → fallback model, both forced into the Pydantic schema."""
    primary = get_model(role, settings).with_structured_output(schema).with_retry(
        stop_after_attempt=3, wait_exponential_jitter=True
    )
    fallback = _model(settings.FALLBACK_MODEL).with_structured_output(schema)
    return primary.with_fallbacks([fallback])


def make_search_llm(settings: Settings, tool: BaseTool) -> Runnable:
    """Tool-calling model, built lazily on first use (so the graph can load without API keys)."""
    built: dict[str, Runnable] = {}

    def _invoke(messages):
        if "r" not in built:
            primary = get_model("reasoning", settings).bind_tools([tool])
            fallback = _model(settings.FALLBACK_MODEL).bind_tools([tool])
            built["r"] = primary.with_fallbacks([fallback])
        return built["r"].invoke(messages)

    return RunnableLambda(_invoke)


class LLM(Protocol):
    def assess_clarity(self, request: HiringRequest, qa_log: list[QA], scores: ClarityScores | None) -> ClarityAssessment: ...
    def write_questions(self, request: HiringRequest, role_options: list[str], reasons: list[str]) -> list[ClarifyingQuestion]: ...
    def propose_titles(self, request: HiringRequest, qa_log: list[QA]) -> TitleProposal: ...
    def extract_skills(self, postings: list[Posting]) -> BatchSkillsDraft: ...
    def write_brief(self, facts: list[str], request: HiringRequest, feedback: str | None) -> BriefDraft: ...
    def estimate_salary(self, request: HiringRequest, anchors: list[tuple[float, float]], sample_titles: list[str], currency: str) -> SalaryEstimate: ...


class GeminiLLM:
    """Default implementation (any provider via settings). One method per structured task."""

    def __init__(self, settings: Settings):
        self.s = settings

    def _call(self, role: str, schema: type[T], system: str, human: str) -> T:
        return structured(role, schema, self.s).invoke([("system", system), ("human", human)])

    @staticmethod
    def _req(r: HiringRequest) -> dict:
        return r.model_dump()

    def assess_clarity(self, request, qa_log, scores):
        human = json.dumps({
            "request": self._req(request),
            "ANSWERS": [q.model_dump() for q in qa_log],
            "decision_model_scores": scores.model_dump() if scores else None,
        })
        return self._call("reasoning", ClarityAssessment, prompt("clarity"), human)

    def write_questions(self, request, role_options, reasons):
        human = json.dumps({"request": self._req(request), "ROLE OPTIONS": role_options, "REASONS": reasons})
        return self._call("reasoning", QuestionSet, prompt("questions"), human).questions[:3]

    def propose_titles(self, request, qa_log):
        human = json.dumps({"request": self._req(request), "answers": [q.model_dump() for q in qa_log]})
        return self._call("reasoning", TitleProposal, prompt("plan"), human)

    def extract_skills(self, postings):
        human = json.dumps([{"id": p.id, "title": p.title, "description": p.description} for p in postings])
        return self._call("fast", BatchSkillsDraft, prompt("skills"), human)

    def write_brief(self, facts, request, feedback):
        human = "REQUEST: " + json.dumps(self._req(request)) + "\nFACTS:\n" + "\n".join(facts)
        if feedback:
            human += f"\n\nYour previous draft was rejected: {feedback}\nFix it using only FACTS."
        return self._call("reasoning", BriefDraft, prompt("brief"), human)

    def estimate_salary(self, request, anchors, sample_titles, currency):
        human = json.dumps({
            "role": request.role, "location": f"{request.region or ''} {request.country}".strip(),
            "currency": currency, "seniority": request.seniority,
            "disclosed_anchors_annual": anchors, "sample_titles": sample_titles[:10],
        })
        return self._call("reasoning", SalaryEstimate, prompt("salary"), human)
