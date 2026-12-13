"""Helpers shared by nodes."""
from __future__ import annotations

from ..schemas import QA, HiringRequest

VAGUE = {
    "", "any", "anything", "whatever", "not sure", "unsure", "idk", "i dont know", "dont know",
    "don't know", "i don't know", "na", "n/a", "none", "?", "either", "all", "no idea", "doesn't matter",
}


def is_vague(answer: str) -> bool:
    return answer.strip().lower().strip(".!") in VAGUE


def answer_for(qa_log: list[QA], qid: str) -> str | None:
    """Latest non-vague answer to question `qid`, else None."""
    for qa in reversed(qa_log):
        if qa.question_id == qid and not is_vague(qa.answer):
            return qa.answer.strip()
    return None


def effective_region(request: HiringRequest, qa_log: list[QA]) -> str | None:
    """The region to search: a city answer replaces the region; 'Whole X' keeps it."""
    ans = answer_for(qa_log, "region")
    if ans and not ans.lower().startswith("whole"):
        return ans
    return request.region


def effective_role_text(request: HiringRequest, qa_log: list[QA]) -> str:
    ans = answer_for(qa_log, "role")
    return f"{request.role} (field: {ans})" if ans else request.role
