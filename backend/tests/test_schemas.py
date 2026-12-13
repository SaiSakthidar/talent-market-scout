from scout.config import get_settings
from scout.schemas import (
    BatchSkillsDraft, BriefDraft, ClarityAssessment, HiringRequest, QuestionSet, SalaryEstimate, TitleProposal,
)


def test_hiring_request_defaults():
    r = HiringRequest(role="Data Analyst", country="in")
    assert r.seniority == "any" and r.region is None and r.currency is None


def test_llm_facing_schemas_have_no_dict_fields():
    for model in (ClarityAssessment, TitleProposal, BatchSkillsDraft, BriefDraft, SalaryEstimate, QuestionSet):
        schema = str(model.model_json_schema())
        assert "additionalProperties" not in schema, model.__name__


def test_settings_defaults():
    s = get_settings()
    assert s.PAGE_CAP == 6 and s.BATCH_SIZE == 50 and s.MIN_CORE == 25 and s.RUN_CALL_BUDGET == 8
