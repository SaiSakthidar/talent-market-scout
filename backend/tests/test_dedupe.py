from factory import make_posting
from scout.dedupe import dedupe, normalise_company

SAME = "About the role: build dashboards and reports for the finance team using SQL and Power BI every day."


def test_normalise_company():
    assert normalise_company("Kadel Labs Pvt. Ltd.") == "kadel labs"


def test_same_id_from_two_variants_merges():
    a, b = make_posting(1), make_posting(1)
    out, merged = dedupe([a, b])
    assert len(out) == 1 and merged == 1


def test_repost_with_identical_description_merges_and_keeps_salary():
    a = make_posting(1, company="Kadel Labs", description=SAME, days_ago=1)
    b = make_posting(2, company="Kadel Labs Pvt Ltd", description=SAME, salary=(1_600_000, 1_800_000), days_ago=3)
    out, merged = dedupe([a, b])
    assert merged == 1 and len(out) == 1
    assert out[0].salary_min == 1_600_000
    assert out[0].created == b.created  # earliest
    assert "1002" in out[0].merged_ids


def test_same_company_title_different_description_not_merged():
    a = make_posting(1, company="Acme", description="Lead the data platform migration to the cloud warehouse.")
    b = make_posting(2, company="Acme", description="Support marketing with weekly campaign performance reporting.")
    out, merged = dedupe([a, b])
    assert len(out) == 2 and merged == 0


def test_review_focus_variant_plus_repost():
    x1, x2 = make_posting(1, company="Cisco", description=SAME), make_posting(1, company="Cisco", description=SAME)
    y = make_posting(2, company="Cisco", description=SAME, salary=(1_000_000, 1_200_000))
    out, merged = dedupe([x1, x2, y])
    assert len(out) == 1 and merged == 2 and out[0].salary_min == 1_000_000


def test_overlap_between_title_searches_is_not_counted_as_a_repost():
    from scout.dedupe import dedupe_detail
    same_ad_from_two_searches = [make_posting(1), make_posting(1)]
    _, same_id, reposts = dedupe_detail(same_ad_from_two_searches)
    assert (same_id, reposts) == (1, 0)
    republished = [make_posting(1, company="Acme", description=SAME), make_posting(2, company="Acme", description=SAME)]
    _, same_id, reposts = dedupe_detail(republished)
    assert (same_id, reposts) == (0, 1)


def test_same_role_with_identical_text_in_different_cities_is_not_a_repost():
    from scout.dedupe import dedupe_detail
    from factory import make_result
    from scout.sources.parse import parse_posting

    def at(i, area):
        r = make_result(i, "Application Developer", "Accenture", description=SAME)
        r["location"] = {"display_name": area[-1], "area": area}
        return parse_posting(r, "v")

    pune, blr, blr2 = at(1, ["India", "Maharashtra", "Pune"]), at(2, ["India", "Karnataka", "Bangalore"]), at(3, ["India", "Karnataka", "Bangalore", "Whitefield"])
    unique, same_id, reposts = dedupe_detail([pune, blr, blr2])
    assert (len(unique), same_id, reposts) == (2, 0, 1)  # Pune and Bangalore stay separate; the two Bangalore ads merge
