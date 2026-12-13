"""Pydantic models: request, plan, postings, stats, brief, and LLM-facing schemas.

LLM-facing schemas are kept provider-portable: flat, Literal enums, no dict fields,
a description on every field.
"""
from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

Confidence = Literal["high", "medium", "low"]
Country = Literal["in", "us", "gb", "au", "ca", "de"]
FamilyLabel = Literal["core", "sibling", "other", "unclassified"]
COUNTRY_NAMES = {"in": "India", "us": "the United States", "gb": "the United Kingdom", "au": "Australia", "ca": "Canada", "de": "Germany"}
CURRENCY_BY_COUNTRY = {"in": "INR", "us": "USD", "gb": "GBP", "au": "AUD", "ca": "CAD", "de": "EUR"}


# ───────────────────────── request & clarify ─────────────────────────
class HiringRequest(BaseModel):
    role: str
    country: Country
    region: str | None = None
    seniority: Literal["any", "junior", "mid", "senior", "lead"] = "any"
    work_mode: Literal["any", "remote", "onsite", "hybrid"] = "any"
    currency: str | None = None


class ClarifyingQuestion(BaseModel):
    id: str = Field(description="Stable id: 'role' or 'region'.")
    field: Literal["role", "region"] = Field(description="Which request field this clarifies.")
    text: str = Field(description="The question shown to the user.")
    options: list[str] = Field(description="2-4 short answer options.")
    allow_other: bool = Field(default=True, description="Whether free text is allowed.")


class QA(BaseModel):
    question_id: str
    question: str
    answer: str


class ClarityScores(BaseModel):
    role_top: str
    role_top_p: float
    role_probs: dict[str, float]
    role_specific_p: float
    region_scope: Literal["none", "city", "metro", "state", "country"]
    region_scope_p: float
    source: Literal["clef", "llm"] = "clef"


class ClarityResult(BaseModel):
    decision: Literal["clear", "unclear", "gray"]
    scores: ClarityScores | None = None
    questions: list[ClarifyingQuestion] = []
    reasons: list[str] = []


class ClarityAssessment(BaseModel):
    """System 2 (LLM) clarity judgement."""

    is_clear: bool = Field(description="True when one unambiguous job search can be built.")
    role_status: Literal["clear", "ambiguous"] = Field(
        description="ambiguous only if interpretations span different occupation families."
    )
    region_status: Literal["clear", "ambiguous"] = Field(
        description="ambiguous only if the region could mean very different search areas."
    )
    questions: list[ClarifyingQuestion] = Field(
        default_factory=list, description="At most 3 targeted questions; empty when clear."
    )
    default_assumptions: list[str] = Field(
        default_factory=list, description="What we assume if the user gives no useful answer."
    )


# ───────────────────────────── planning ─────────────────────────────
class QuestionSet(BaseModel):
    questions: list[ClarifyingQuestion] = Field(description="1-3 questions, only for what is ambiguous.")


class TitleProposal(BaseModel):
    title: str = Field(description="Clean job title to search, e.g. 'software engineer'.")
    variants: list[str] = Field(
        description="2-3 other titles employers use for the same job (synonyms, not seniority)."
    )
    rationale: str = Field(description="One short line explaining the choice.")


class SearchPlan(BaseModel):
    title: str
    variants: list[str]
    country: Country
    where: str | None = None
    max_days_old: int = 30
    page_cap: int
    est_calls: int
    rationale: str = ""

    @property
    def all_titles(self) -> list[str]:
        return [self.title, *[v for v in self.variants if v != self.title]]


# ───────────────────────────── postings ─────────────────────────────
class Posting(BaseModel):
    id: str
    title: str
    company: str
    location: str = ""
    area: list[str] = []
    created: datetime
    description: str = ""
    salary_min: float | None = None
    salary_max: float | None = None
    salary_predicted: bool = False
    contract_time: str | None = None
    redirect_url: str = ""
    category: str | None = None
    variant: str = ""
    family: FamilyLabel = "unclassified"
    merged_ids: list[str] = []


class PostingSkills(BaseModel):
    posting_id: str = Field(description="The posting id exactly as given.")
    skills: list[str] = Field(
        description="Canonical skill/tool/technology names stated in the posting (max 12)."
    )


class BatchSkillsDraft(BaseModel):
    items: list[PostingSkills]


class BatchSkills(BaseModel):
    batch_id: int
    items: list[PostingSkills]


class SalaryEstimate(BaseModel):
    low: float = Field(description="Low end of a typical annual range, in the stated currency.")
    high: float = Field(description="High end of a typical annual range.")
    currency: str = Field(description="ISO currency code.")
    period: Literal["annual"] = "annual"
    rationale: str = Field(description="One or two sentences explaining the estimate.")


# ─────────────────────────────── stats ───────────────────────────────
class SalaryStats(BaseModel):
    n_core: int
    n_disclosed: int
    disclosure_rate: float
    median: float | None = None
    p25: float | None = None
    p75: float | None = None
    currency: str
    raw_ranges: list[tuple[float, float]] = []
    basis: Literal["postings", "model_estimate_anchored", "model_estimate"]
    estimate: SalaryEstimate | None = None
    top_employer: str | None = None          # employer with the most disclosed salaries
    top_employer_share: float = 0.0          # its share of disclosed salaries (concentration)


class SkillStat(BaseModel):
    name: str
    count: int
    share: float
    confidence: Confidence


class OutlookDriver(BaseModel):
    label: str
    detail: str
    rating: Literal["low", "moderate", "high", "normal", "elevated", "n/a"]


class MarketStats(BaseModel):
    counts: dict[str, int]
    fetched: int
    duplicates_merged: int
    core: int
    sibling: int
    excluded: int
    capped: bool
    distinct_employers: int
    top_employers: list[tuple[str, int]]
    recency: dict[str, int]
    salary: SalaryStats
    skills: list[SkillStat]
    postings_stating_skills: int = 0
    volume_confidence: Confidence
    outlook: Literal["Favourable", "Competitive", "Hard to fill"]
    outlook_score: float = 0.0               # demand intensity for the search scope, 0..1
    outlook_confidence: Confidence
    outlook_drivers: list[OutlookDriver] = []
    outlook_signals: int = 0                 # how many heavy-hiring signals fired
    total_matches: int = 0                   # the jobs API's own total for the searches (not the capped sample)
    scope: Literal["city", "state", "country"] = "city"


# ─────────────────────────────── brief ───────────────────────────────
class DraftInsight(BaseModel):
    statement: str = Field(description="One finding, using only numbers from FACTS.")
    category: Literal["demand", "pay", "skills", "employers"]
    fact_keys: list[str] = Field(description="FACT keys this statement relies on.")


class BriefDraft(BaseModel):
    summary: str = Field(description="2-3 sentences on the market for this role and location.")
    insights: list[DraftInsight] = Field(description="3-6 findings.")
    recommended_title: str = Field(description="Suggested job title for the ad.")
    lead_skills: list[str] = Field(description="Top skills to lead the job description with.")
    outlook_reason: str = Field(description="One line justifying the given outlook verdict.")
    market_context: str | None = Field(
        default=None,
        description="Optional one line of general knowledge about talent supply, no numbers.",
    )


class Insight(BaseModel):
    statement: str
    category: Literal["demand", "pay", "skills", "employers"]
    confidence: Confidence
    n_postings: int
    evidence_ids: list[str] = []


class SalaryBand(BaseModel):
    low: float | None
    high: float | None
    currency: str
    period: Literal["annual"] = "annual"
    basis: Literal["postings", "model_estimate_anchored", "model_estimate"]
    n_disclosed: int
    disclosure_rate: float
    raw_ranges: list[tuple[float, float]] = []
    rationale: str | None = None


class Recommendations(BaseModel):
    job_title: str
    salary_band: SalaryBand
    lead_skills: list[str]


class HiringOutlook(BaseModel):
    verdict: Literal["Favourable", "Competitive", "Hard to fill"]
    reason: str
    confidence: Confidence


class MarketContext(BaseModel):
    text: str
    source: Literal["model_knowledge"] = "model_knowledge"


class RunNotes(BaseModel):
    questions_and_answers: list[QA] = []
    search_plan: dict | None = None
    api_calls: int = 0
    counts: dict[str, int] = {}
    fetched: int = 0
    duplicates_merged: int = 0
    core: int = 0
    sibling: int = 0
    excluded: int = 0
    broaden_retries: int = 0
    assumptions: list[str] = []
    data_limitations: list[str] = []
    errors: list[str] = []


class MarketBrief(BaseModel):
    role: str
    location: str
    summary: str
    insights: list[Insight]
    recommendations: Recommendations
    hiring_outlook: HiringOutlook
    market_context: MarketContext | None = None
    run_notes: RunNotes
