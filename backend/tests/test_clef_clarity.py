import httpx
import pytest
import respx

from fakes import FakeDecisionModel, ambiguous_answers, clear_answers
from factory import make_posting
from scout.clarity import classify_family, decide, role_options, rule_family, scores_from_answers
from scout.clef import ClefClient, DecisionModelError

URL = "https://api.cloudflare.com/client/v4/accounts/acct/ai/run/@cf/cloudflare/clef-flash"
T, G = 0.75, 0.55


@respx.mock
def test_clef_client_posts_state_and_questions():
    route = respx.post(URL).mock(return_value=httpx.Response(200, json={"success": True, "result": {"answers": {"a": {"noul": 0.5}}}}))
    out = ClefClient("acct", "tok", "@cf/cloudflare/clef-flash").decide({"x": 1}, {"a": {"type": "noul"}})
    assert out == {"a": {"noul": 0.5}}
    req = route.calls.last.request
    assert req.headers["authorization"] == "Bearer tok" and b'"questions"' in req.content


@respx.mock
def test_clef_client_raises_on_failure():
    respx.post(URL).mock(return_value=httpx.Response(200, json={"success": False, "errors": ["x"]}))
    with pytest.raises(DecisionModelError):
        ClefClient("acct", "tok", "@cf/cloudflare/clef-flash").decide({}, {})


def test_decide_clear_for_confident_specific_role():
    assert decide(scores_from_answers(clear_answers()), "Bangalore", T, G)[0] == "clear"


def test_decide_unclear_for_engineer_texas():
    d, reasons = decide(scores_from_answers(ambiguous_answers()), "Texas", T, G)
    assert d == "unclear" and any("role" in r for r in reasons) and any("location" in r for r in reasons)


def test_decide_gray_zone():
    assert decide(scores_from_answers(clear_answers(p=0.6)), "Bangalore", T, G)[0] == "gray"


def test_decide_no_region_is_clear_with_note():
    d, reasons = decide(scores_from_answers(clear_answers()), None, T, G)
    assert d == "clear" and any("country-wide" in r for r in reasons)


def test_decide_resolved_fields_are_not_asked_again():
    d, _ = decide(scores_from_answers(ambiguous_answers()), "Texas", T, G, role_resolved=True, region_resolved=True)
    assert d == "clear"


def test_role_options_are_top_families():
    assert role_options(scores_from_answers(ambiguous_answers()))[:3] == [
        "Software engineering", "Civil engineering", "Mechanical engineering"]


def test_family_fallback_when_decision_model_down():
    ps = [make_posting(1, "Sr. Data Analyst"), make_posting(2, "Data Governance Analyst")]
    out, notes = classify_family(None, "data analyst", ps)
    assert [p.family for p in out] == ["core", "sibling"] and notes
    assert rule_family("Business Analyst", "SR Business Intelligence Analyst") == "sibling"
    out2, _ = classify_family(FakeDecisionModel(fail=True), "data analyst", ps)
    assert [p.family for p in out2] == ["core", "sibling"]  # outage falls back; never drops


def test_family_filter_uses_decision_model_labels():
    ps = [make_posting(1, "Data Analyst"), make_posting(2, "Data Governance Analyst"),
          make_posting(3, "Data Management Financial Controller-Analyst")]
    out, _ = classify_family(FakeDecisionModel(), "data analyst", ps)
    assert [p.family for p in out] == ["core", "sibling", "other"]
