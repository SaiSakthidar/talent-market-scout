from factory import make_adzuna_page
from scout.sources.parse import clean_text, parse_page


def test_clean_text_removes_entity_debris():
    assert clean_text("a&xa;&xa;b &amp; c") == "a b & c"


def test_parse_page_maps_fields():
    count, ps = parse_page(make_adzuna_page(3, 63, salary_every=2), "data analyst")
    assert count == 63 and len(ps) == 3
    assert ps[0].variant == "data analyst" and ps[0].created.tzinfo is not None
    assert any(p.salary_min for p in ps)


def test_parse_page_tolerates_missing_fields():
    raw = {"count": 1, "results": [{"id": 5, "title": "Analyst", "created": "bad-date", "description": "x"}]}
    count, ps = parse_page(raw, "v")
    assert count == 1 and ps[0].company == "Unknown" and ps[0].salary_min is None and not ps[0].salary_predicted


def test_parse_page_skips_garbage_rows_and_flags_predicted():
    raw = {"count": 2, "results": [{"title": "no id"}, {"id": "9", "title": "T", "salary_min": "5", "salary_is_predicted": "1"}]}
    _, ps = parse_page(raw, "v")
    assert len(ps) == 1 and ps[0].salary_predicted is True
