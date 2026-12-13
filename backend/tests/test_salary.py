import pytest

from factory import make_posting
from scout.salary import annualise, check_estimate, posting_midpoint, salary_stats
from scout.schemas import SalaryEstimate


def test_annualise_monthly_inr():
    assert annualise(50_000, "INR") == (600_000, "monthly")


def test_annualise_hourly_usd():
    assert annualise(40, "USD") == (83_200, "hourly")


def test_hourly_and_annual_mix_normalised():
    hourly = make_posting(1, salary=(40, 40))
    annual = make_posting(2, salary=(90_000, 90_000))
    assert posting_midpoint(hourly, "USD") == 83_200
    assert posting_midpoint(annual, "USD") == 90_000


def test_predicted_salary_excluded():
    assert posting_midpoint(make_posting(1, salary=(1_000_000, 1_200_000), predicted=True), "INR") is None


def _core(n_with, n_without=0):
    return [make_posting(i, salary=(1_000_000 + i * 100_000,) * 2) for i in range(n_with)] + [
        make_posting(100 + i) for i in range(n_without)
    ]


def test_tier_postings_when_8_disclosed():
    s = salary_stats(_core(8, 2), "INR")
    assert s.basis == "postings" and s.n_disclosed == 8 and s.disclosure_rate == 0.8
    assert s.median == pytest.approx(1_350_000) and s.p25 < s.median < s.p75


def test_tier_anchored_when_3_disclosed():
    s = salary_stats(_core(3, 7), "INR")
    assert s.basis == "model_estimate_anchored" and s.median is None and len(s.raw_ranges) == 3


def test_tier_estimate_when_none():
    s = salary_stats(_core(0, 5), "INR")
    assert s.basis == "model_estimate" and s.n_disclosed == 0 and s.raw_ranges == []


def test_currency_conversion_applied_only_when_different():
    s = salary_stats(_core(8), "USD", source_currency="INR")
    assert s.median < 30_000  # INR ~1.3M -> ~15k USD


def test_check_estimate_widens_to_anchor():
    est = SalaryEstimate(low=600_000, high=900_000, currency="INR", rationale="x")
    fixed, notes = check_estimate(est, [(1_600_000, 1_800_000)])
    assert fixed.high >= 1_800_000 and any("widened" in n for n in notes)


def test_check_estimate_swaps_and_rounds():
    est = SalaryEstimate(low=1_449_000, high=912_000, currency="INR", rationale="x")
    fixed, _ = check_estimate(est, [])
    assert fixed.low == 900_000 and fixed.high == 1_400_000
