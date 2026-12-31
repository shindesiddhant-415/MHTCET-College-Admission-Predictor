"""
Recommendation Engine Tests: Suitability Grouping, Eligibility Rules, and Ordering
"""

import pytest
from src.recommendations.recommendation_engine import MHTCETRecommender


@pytest.fixture
def recommender():
    return MHTCETRecommender()


def test_tc5_no_matching_preferences(recommender):
    """TC-5: Selected filters returning zero colleges display clear no-results message"""
    res = recommender.recommend(
        student_percentile=90.0,
        seat_category="GOPENS",
        preferred_branches=["Nonexistent Bioengineering"],
        preferred_regions=["Nonexistent City"]
    )
    assert res["status"] == "no_results"
    assert len(res["recommendations"]) == 0


def test_suitability_grouping(recommender):
    """Verify that recommendations contain Safer, Moderate, and/or Reach based on gap"""
    res = recommender.recommend(
        student_percentile=96.30,
        seat_category="GOPENS",
        seat_pool="State Level",
        preferred_branches=["Computer Engineering", "Information Technology"],
        top_n=25
    )
    assert res["status"] == "success"
    recs = res["recommendations"]
    assert len(recs) > 0

    for r in recs:
        assert r["suitability_group"] in ["Above Forecast", "Near Forecast", "Below Forecast"]
        if r["suitability_group"] == "Above Forecast":
            assert r["percentile_gap"] > res["margin"]
        elif r["suitability_group"] == "Near Forecast":
            assert -res["margin"] <= r["percentile_gap"] <= res["margin"]
        elif r["suitability_group"] == "Below Forecast":
            assert r["percentile_gap"] < -res["margin"]


def test_recommendation_sorting(recommender):
    """Verify Above Forecast options come first, followed by Near Forecast, followed by Below Forecast"""
    res = recommender.recommend(
        student_percentile=94.0,
        seat_category="GOPENS",
        top_n=20
    )
    recs = res["recommendations"]
    groups = [r["suitability_group"] for r in recs]
    if "Above Forecast" in groups and "Below Forecast" in groups:
        first_below_idx = groups.index("Below Forecast")
        last_above_idx = max(i for i, g in enumerate(groups) if g == "Above Forecast")
        assert last_above_idx < first_below_idx


def test_cet_suffix_pool_eligibility_rejected(recommender):
    """GOPENS (State Level suffix 'S') must not be combined with Home University pool"""
    res = recommender.recommend(
        student_percentile=96.30,
        seat_category="GOPENS",
        seat_pool="Home University Seats Allotted to Home University Candidates"
    )
    assert res["status"] == "error"
    assert "State Level" in res["message"]


def test_male_excludes_ladies_and_womens_colleges(recommender):
    """Male candidates cannot apply to Ladies codes or women's-only institutes"""
    err_res = recommender.recommend(
        student_percentile=96.30,
        seat_category="LOPENS",
        seat_pool="State Level",
        gender="Male"
    )
    assert err_res["status"] == "error"

    ok_res = recommender.recommend(
        student_percentile=96.30,
        seat_category="GOPENS",
        seat_pool="State Level",
        preferred_regions=["Pune"],
        gender="Male",
        top_n=50
    )
    assert ok_res["status"] == "success"
    for r in ok_res["recommendations"]:
        assert "women" not in r["institute_name"].lower(), f"Women's college leaked: {r['institute_name']}"
        assert not r.get("is_womens_college", False)
