"""
Unit Tests for FastAPI REST Backend (Powering the React Frontend)
"""

import math
from fastapi.testclient import TestClient
from api.main import (
    app,
    health_check,
    get_overview,
    get_filter_options,
    get_recommendations,
    get_trends,
    get_model_performance,
    compare_colleges,
    get_manifest,
    RecommendationRequest
)


def test_api_health():
    res = health_check()
    assert res["status"] == "ok"
    assert "React" in res["app"]


def test_api_overview():
    res = get_overview()
    assert res["total_records"] >= 250000
    assert res["total_colleges"] >= 350
    assert res["total_branches"] >= 100
    assert res["competitive_tier_val_mae"] < 3.0
    assert "year_distribution" in res


def test_api_filters():
    res = get_filter_options()
    assert "categories" in res
    assert "GOPENS" in res["categories"]
    assert "pools" in res
    assert "universities" in res
    assert "branches" in res
    assert len(res["colleges"]) >= 350


def test_api_recommend_endpoint():
    req = RecommendationRequest(
        student_percentile=96.30,
        seat_category="GOPENS",
        seat_pool="State Level",
        preferred_branches=["Computer Engineering", "Computer Science and Engineering"],
        preferred_regions=["Pune"],
        cap_round=1,
        top_n=20
    )
    res = get_recommendations(req)
    assert res["status"] == "success"
    assert res["mode"] == "live"
    assert len(res["recommendations"]) > 0
    assert res["recommendations"][0]["suitability_group"] in ["Above Forecast", "Near Forecast", "Below Forecast"]
    assert "course_code" in res["recommendations"][0]


def test_api_invalid_pool_category_pair():
    req = RecommendationRequest(
        student_percentile=96.30,
        seat_category="GOPENS",
        seat_pool="Home University Seats Allotted to Home University Candidates",
        cap_round=1,
        top_n=10
    )
    res = get_recommendations(req)
    assert res["status"] == "error"
    assert "State Level" in res["message"]


def test_api_trends_endpoint():
    res = get_trends(
        institutes=["COEP Technological University"],
        branches=["Computer Science and Engineering"],
        category="GOPENS"
    )
    assert len(res["yearly_trends"]) > 0
    assert len(res["round_progression"]) > 0


def test_api_model_performance():
    res = get_model_performance()
    assert "leaderboard" in res
    assert len(res["leaderboard"]) == 6
    assert "error_breakdowns" in res
    assert len(res["error_breakdowns"]["by_round"]) == 4
    assert "plots" in res


def test_api_compare_preserves_distinct_choice_codes():
    res = compare_colleges(
        institutes=[
            "MIT Academy of Engineering,Alandi, Pune",
            "Pune Institute of Computer Technology"
        ],
        branch="Computer Engineering",
        category="GOPENS"
    )
    assert len(res["cutoffs"]) > 0
    intake_by_code = {str(r["course_code"]): int(r["total_intake"]) for r in res["intake"]}
    assert intake_by_code.get("0614624510") == 360
    assert intake_by_code.get("0614624530E") == 120
    assert intake_by_code.get("0627124510") == 240


def test_api_manifest_clean_json():
    res = get_manifest()
    assert len(res["manifest"]) == 18
    for row in res["manifest"]:
        for val in row.values():
            if isinstance(val, float):
                assert not math.isnan(val), f"Found NaN in manifest row: {row}"


def test_http_all_endpoints_serialize_cleanly():
    """Verify full HTTP + Starlette JSON serialization (catches NaN float 500s)."""
    client = TestClient(app)

    assert client.get("/api/health").status_code == 200
    assert client.get("/api/overview").status_code == 200
    assert client.get("/api/filters").status_code == 200
    assert client.get("/api/model-performance").status_code == 200
    assert client.get("/api/manifest").status_code == 200
    assert client.get(
        "/api/trends",
        params=[
            ("institutes", "COEP Technological University"),
            ("branches", "Computer Science and Engineering"),
            ("category", "GOPENS"),
        ],
    ).status_code == 200
    assert client.get(
        "/api/compare",
        params=[
            ("institutes", "MIT Academy of Engineering,Alandi, Pune"),
            ("institutes", "Pune Institute of Computer Technology"),
            ("branch", "Computer Engineering"),
            ("category", "GOPENS"),
        ],
    ).status_code == 200

    rec_res = client.post(
        "/api/recommend",
        json={
            "student_percentile": 96.3,
            "seat_category": "GOPENS",
            "seat_pool": "State Level",
            "preferred_branches": [
                "Computer Engineering",
                "Computer Science and Engineering",
                "Information Technology",
                "Artificial Intelligence and Data Science",
                "Artificial Intelligence and Machine Learning",
            ],
            "cap_round": 1,
            "top_n": 30,
        },
    )
    assert rec_res.status_code == 200, f"/api/recommend failed: {rec_res.text}"
    payload = rec_res.json()
    assert payload["status"] == "success"
    assert len(payload["recommendations"]) > 0

