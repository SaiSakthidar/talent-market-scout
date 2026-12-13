"""System 1 clarity scoring + the posting family filter (both use the decision model).

Principle: the decision model (or rules) decides; the LLM only writes wording.
"""
from __future__ import annotations

import re

from .clef import DecisionModel, DecisionModelError
from .schemas import ClarifyingQuestion, ClarityScores, HiringRequest, Posting

OCCUPATION_FAMILIES: dict[str, str] = {
    "software_engineering": "Software engineering: developers, programmers, backend/frontend/full-stack, DevOps, QA automation",
    "data_analytics": "Data and analytics: data analyst, BI analyst, data scientist, data engineer, reporting",
    "civil_engineering": "Civil and structural engineering: construction, infrastructure, site engineering",
    "mechanical_engineering": "Mechanical and manufacturing engineering: design, production, HVAC, automotive",
    "electrical_electronics": "Electrical, electronics and embedded engineering",
    "business_analysis": "Business and systems analysis: business analyst, product analyst, process analyst",
    "finance_accounting": "Finance, accounting, audit, tax and banking",
    "sales_marketing": "Sales, marketing, growth and business development",
    "healthcare_clinical": "Healthcare and clinical: nurses, doctors, pharmacists, technicians",
    "operations_logistics": "Operations, supply chain, logistics and warehouse",
    "hr_people": "Human resources, recruiting and people operations",
    "design_creative": "Design and creative: UX/UI, graphic, content, video",
    "customer_support": "Customer support and service",
    "other": "Any other occupation, or a role too generic to place in a family",
}
FAMILY_LABELS = {
    "software_engineering": "Software engineering", "data_analytics": "Data & analytics",
    "civil_engineering": "Civil engineering", "mechanical_engineering": "Mechanical engineering",
    "electrical_electronics": "Electrical / electronics engineering",
    "business_analysis": "Business / systems analysis", "finance_accounting": "Finance & accounting",
    "sales_marketing": "Sales & marketing", "healthcare_clinical": "Healthcare",
    "operations_logistics": "Operations & logistics", "hr_people": "HR & recruiting",
    "design_creative": "Design & creative", "customer_support": "Customer support", "other": "Something else",
}
REGION_SCOPES: dict[str, str] = {
    "city": "A single city or town",
    "metro": "A metropolitan area or a small cluster of neighbouring cities",
    "state": "A whole state, province or large region containing many cities",
    "country": "An entire country",
}
ROLE_SPECIFIC_MIN = 0.6


def build_clarity_questions(include_region: bool) -> dict[str, dict]:
    q: dict[str, dict] = {
        "role_family": {
            "type": "choice",
            "instructions": "Which occupation family does the requested job role belong to? Pick the single best fit.",
            "criteria": OCCUPATION_FAMILIES,
        },
        "role_specific": {
            "type": "noul",
            "instructions": (
                "Is the requested role title specific enough to search directly, meaning it names a particular "
                "field, technology or specialty (for example 'Pharmacist', 'Welder', 'iOS Developer')? "
                "Answer no if it is only a generic job word with no field named "
                "(for example 'Officer', 'Specialist', 'Executive', 'Associate', 'Coordinator')."
            ),
        },
    }
    if include_region:
        q["region_scope"] = {
            "type": "choice",
            "instructions": "What geographic scope does the location describe?",
            "criteria": REGION_SCOPES,
        }
    return q


def _choice(ans: dict) -> tuple[str, float, dict[str, float]]:
    probs = {k: float(v) for k, v in (ans.get("probabilities") or {}).items()}
    pick = ans.get("choice") or (max(probs, key=probs.get) if probs else "other")
    return pick, probs.get(pick, float(ans.get("confidence", 0.0))), probs


def scores_from_answers(answers: dict[str, dict]) -> ClarityScores:
    fam, fam_p, fam_probs = _choice(answers.get("role_family", {}))
    spec = float((answers.get("role_specific") or {}).get("noul", 0.0))
    if "region_scope" in answers:
        scope, scope_p, _ = _choice(answers["region_scope"])
    else:
        scope, scope_p = "none", 1.0
    return ClarityScores(
        role_top=fam, role_top_p=fam_p, role_probs=fam_probs, role_specific_p=spec,
        region_scope=scope if scope in REGION_SCOPES or scope == "none" else "city",  # type: ignore[arg-type]
        region_scope_p=scope_p, source="clef",
    )


def clef_state(request: HiringRequest, role_hint: str = "", region_hint: str = "") -> dict:
    return {
        "requested_role": f"{request.role} {role_hint}".strip(),
        "country": request.country,
        "location": f"{request.region or ''} {region_hint}".strip() or "(none given)",
    }


def decide(
    scores: ClarityScores,
    region: str | None,
    theta: float,
    gray_low: float,
    role_resolved: bool = False,
    region_resolved: bool = False,
) -> tuple[str, list[str]]:
    """Rule on the scores: returns (clear|unclear|gray, reasons). Fields the user already
    answered with something specific are resolved and never re-asked."""
    reasons: list[str] = []
    unclear = False
    gray = False
    if role_resolved:
        pass
    elif scores.role_top_p >= theta and scores.role_specific_p >= ROLE_SPECIFIC_MIN:
        pass
    elif scores.role_top_p >= theta:
        unclear = True
        reasons.append(f"role is generic (specificity {scores.role_specific_p:.2f} < {ROLE_SPECIFIC_MIN})")
    elif scores.role_top_p >= gray_low:
        gray = True
        reasons.append(f"role family uncertain (top p={scores.role_top_p:.2f}, between {gray_low} and {theta})")
    else:
        unclear = True
        reasons.append(f"role spans several families (top p={scores.role_top_p:.2f} < {gray_low})")
    if not region:
        reasons.append("no city/region given: searching country-wide")
    elif not region_resolved and scores.region_scope in ("state", "country"):
        unclear = True
        reasons.append(f"location '{region}' is a {scores.region_scope}-wide area")
    return ("unclear" if unclear else "gray" if gray else "clear"), reasons


GENERIC_ROLE_WORDS = {
    "engineer", "manager", "developer", "consultant", "analyst", "technician", "specialist",
    "executive", "officer", "associate", "assistant", "administrator", "coordinator", "lead",
}


def heuristic_reasons(request: HiringRequest) -> list[str]:
    """Last-resort check (no decision model and no LLM): a lone generic word is ambiguous."""
    words = _TOKEN.findall(request.role.lower())
    return ["role is a single generic word"] if len(words) == 1 and words[0] in GENERIC_ROLE_WORDS else []


def role_options(scores: ClarityScores, k: int = 3) -> list[str]:
    ranked = sorted(scores.role_probs.items(), key=lambda kv: -kv[1])
    labels = [FAMILY_LABELS.get(f, f) for f, _ in ranked if f != "other"][:k]
    return labels or [FAMILY_LABELS["other"]]


def template_questions(
    request: HiringRequest, scores: ClarityScores | None, reasons: list[str]
) -> list[ClarifyingQuestion]:
    """Deterministic question wording used when the LLM is unavailable."""
    qs: list[ClarifyingQuestion] = []
    if any("role" in r for r in reasons) or scores is None:
        opts = role_options(scores) if scores else ["Software", "Data", "Other field"]
        qs.append(ClarifyingQuestion(
            id="role", field="role", text=f"'{request.role}' could mean several fields. Which one do you mean?",
            options=opts,
        ))
    if any("location" in r for r in reasons):
        qs.append(ClarifyingQuestion(
            id="region", field="region",
            text=f"'{request.region}' covers a wide area. Search the whole area or one city?",
            options=[f"Whole {request.region}", "A specific city (type it below)"],
        ))
    return qs[:3]


# ─────────────────────────── posting family filter ───────────────────────────
_FAMILY_CRITERIA = {
    "core": "The posting is for this role itself, including hybrid titles that contain it",
    "sibling": "A neighbouring role in the same area but a different job (systems, governance, operations or similar variants)",
    "other": "A different job that only matches by wording",
}
_TOKEN = re.compile(r"[a-z0-9]+")
CHUNK = 20


def rule_family(requested_role: str, title: str, extra_titles: list[str] | None = None) -> str:
    """Fallback: any approved title appears contiguously in the posting title → core, else sibling."""
    have = _TOKEN.findall(title.lower())
    for role in [requested_role, *(extra_titles or [])]:
        want = _TOKEN.findall(role.lower())
        n = len(want)
        if n and any(have[i : i + n] == want for i in range(len(have) - n + 1)):
            return "core"
    return "sibling"


def classify_family(
    model: DecisionModel | None, requested_role: str, postings: list[Posting], titles: list[str] | None = None
) -> tuple[list[Posting], list[str]]:
    """Label each posting core / sibling / other.

    Rules decide the certain cases (an approved title appears in the posting title → core); the
    decision model only sees the fuzzy remainder, from the TITLE alone (description snippets are
    mostly company boilerplate and drown the signal). Without a model the remainder is 'sibling'.
    """
    labels: dict[str, str] = {}
    fuzzy: list[Posting] = []
    for p in postings:
        if rule_family(requested_role, p.title, titles) == "core":
            labels[p.id] = "core"
        else:
            fuzzy.append(p)
    fell_back = 0
    for start in range(0, len(fuzzy), CHUNK):
        chunk = fuzzy[start : start + CHUNK]
        answers: dict[str, dict] = {}
        if model is not None:
            questions = {
                str(i): {
                    "type": "choice",
                    "instructions": (
                        f"Requested role: {requested_role}. Posting title: {p.title}. "
                        "How does this posting relate to the requested role?"
                    ),
                    "criteria": _FAMILY_CRITERIA,
                }
                for i, p in enumerate(chunk)
            }
            try:
                answers = model.decide({"requested_role": requested_role}, questions)
            except DecisionModelError:
                answers = {}
        for i, p in enumerate(chunk):
            label = (answers.get(str(i)) or {}).get("choice")
            if label not in ("core", "sibling", "other"):
                label, fell_back = "sibling", fell_back + 1
            labels[p.id] = label
    notes = []
    if fell_back:
        notes.append(f"limitation: family filter marked {fell_back} posting(s) adjacent without a decision-model verdict")
    return [p.model_copy(update={"family": labels[p.id]}) for p in postings], notes
