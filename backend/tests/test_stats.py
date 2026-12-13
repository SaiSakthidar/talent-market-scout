from datetime import datetime, timezone

from factory import make_posting
from scout.schemas import BatchSkills, PostingSkills
from scout.stats import aggregate, canonical_skill, outlook, skill_stats, volume_confidence

NOW = datetime.now(timezone.utc)


def test_skill_counted_once_per_posting_and_aliases_merge():
    b = [BatchSkills(batch_id=0, items=[PostingSkills(posting_id="1", skills=["Postgres", "PostgreSQL", "SQL"]),
                                         PostingSkills(posting_id="2", skills=["postgres"])])]
    stats = {s.name: s.count for s in skill_stats(b, 2)}
    assert stats["PostgreSQL"] == 2 and stats["SQL"] == 1
    assert canonical_skill("PowerBI") == "Power BI"


def test_confidence_thresholds():
    assert (volume_confidence(29), volume_confidence(30), volume_confidence(9)) == ("medium", "high", "low")


# outlook(core, demand, employers, total_matches, scope, capped, repost_share, per_employer, top5_share)
def test_outlook_thin_evidence_defaults_competitive_low():
    v, _, c, _, _ = outlook(5, 5, 5, 5, "city", False, 0.0, 1.0, 1.0)
    assert (v, c) == ("Competitive", "low")


def test_hard_to_fill_needs_high_demand_and_two_heavy_hiring_signals():
    # the recorded Austin search: 401 matches, bulk hiring per employer and a few dominant employers
    v, intensity, _, drivers, n = outlook(160, 179, 76, 401, "city", False, 0.10, 2.36, 0.38)
    assert (v, n) == ("Hard to fill", 2) and intensity >= 0.67
    assert [d.label for d in drivers] == ["Demand for this search area", "Repeat postings", "Bulk hiring", "Concentration"]


def test_high_demand_alone_is_only_competitive():
    # a huge nationwide market with ordinary hiring patterns: lots of demand, no sign of scarcity
    assert outlook(250, 290, 190, 9000, "country", True, 0.12, 1.5, 0.12)[0] == "Competitive"
    # the India report that was wrongly 'Hard to fill': 166 core, 14% reposts, 1.4 openings per employer
    assert outlook(166, 254, 176, 4000, "country", True, 43 / 297, 1.44, 0.20)[0] == "Competitive"


def test_the_same_demand_is_judged_against_its_scope():
    city = outlook(60, 70, 50, 400, "city", False, 0.05, 1.2, 0.1)[1]
    country = outlook(60, 70, 50, 400, "country", False, 0.05, 1.2, 0.1)[1]
    assert city > 0.9 and country < 0.2  # 400 matches is busy for a city and modest for a whole country


def test_favourable_needs_low_demand_no_signals_and_a_trustworthy_total():
    assert outlook(30, 35, 33, 40, "city", False, 0.02, 1.06, 0.2)[0] == "Favourable"
    assert outlook(30, 35, 33, 40, "city", True, 0.02, 1.06, 0.2)[0] == "Competitive"  # capped: the total is only a lower bound


def test_tiny_samples_never_trigger_difficulty_signals():
    v, _, _, drivers, n = outlook(12, 14, 4, 400, "city", False, 0.5, 3.5, 1.0)
    assert n == 0 and v == "Competitive" and drivers[1].rating == "n/a"


def test_outlook_confidence_never_exceeds_medium():
    for args in [(160, 179, 76, 401, "city", False, 0.1, 2.4, 0.4), (600, 650, 300, 3000, "country", False, 0.1, 1.2, 0.1)]:
        assert outlook(*args)[2] in ("medium", "low")


def test_aggregate_excludes_other_family_and_counts_demand():
    ps = [make_posting(i, family="core", company=f"C{i}") for i in range(4)]
    ps += [make_posting(10, family="sibling", company="S"), make_posting(11, family="other", company="O")]
    s = aggregate(ps, [], {"k": 6}, 3, False, "INR", NOW)
    assert (s.core, s.sibling, s.excluded, s.fetched, s.duplicates_merged) == (4, 1, 1, 9, 3)
    assert s.distinct_employers == 5  # core + sibling companies, not 'other'
    assert s.recency["30d"] == 5


def test_search_overlap_does_not_inflate_the_repeat_posting_signal():
    ps = [make_posting(i, company=f"C{i}") for i in range(40)]
    overlap_only = aggregate(ps, [], {"k": 400}, 30, False, "USD", NOW, reposts_merged=0)
    all_reposts = aggregate(ps, [], {"k": 400}, 30, False, "USD", NOW, reposts_merged=30)
    rate = lambda s: next(d for d in s.outlook_drivers if d.label == "Repeat postings")
    assert rate(overlap_only).rating == "normal" and rate(all_reposts).rating == "elevated"
