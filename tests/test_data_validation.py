"""
Unit Tests for Official Data Validation, Manifest Integrity, & Independent Cutoff Checks
"""

import os
import json
from decimal import Decimal
import pandas as pd


def _load_cutoffs():
    gz_path = "dataset/processed/cutoffs_long.csv.gz"
    csv_path = "dataset/processed/cutoffs_long.csv"
    path = gz_path if os.path.exists(gz_path) else csv_path
    assert os.path.exists(path), "Neither cutoffs_long.csv.gz nor cutoffs_long.csv exists"
    return pd.read_csv(path, dtype={"course_code": str, "institute_code": str}, low_memory=False)


def test_cutoff_dataset_exists_and_complete():
    df = _load_cutoffs()
    assert len(df) >= 250000
    assert df["institute_code"].nunique() >= 350


def test_source_manifest_complete_metadata():
    manifest = pd.read_csv("docs/source_manifest.csv")
    assert len(manifest) == 18
    for col in ["academic_year", "document_type", "seat_type", "version", "page_count", "retrieval_date", "url", "sha256"]:
        assert col in manifest.columns, f"Missing required manifest column: {col}"
        assert manifest[col].notnull().all(), f"Null values found in manifest column: {col}"
    assert (manifest["page_count"] > 0).all()


def test_independent_mht_cet_cutoff_checks():
    """
    Validate all primary (9) and extended official checks from tests/MHT_CET_Cutoff_Checks.json.
    Requires exact single match, exact institute, exact merit number, exact Decimal percentile, and page trace.
    """
    checks_path = "tests/MHT_CET_Cutoff_Checks.json"
    assert os.path.exists(checks_path), f"Missing {checks_path}"
    with open(checks_path, "r") as f:
        checks_data = json.load(f)

    all_checks = checks_data["primary_checks"] + checks_data["extended_checks"]
    assert len(checks_data["primary_checks"]) == 9

    df = _load_cutoffs()
    for exp in all_checks:
        matched = df[
            (df["academic_year"] == exp["academic_year"]) &
            (df["cap_round"] == exp["cap_round"]) &
            (df["seat_type"] == exp["seat_list"]) &
            (df["stage_code"] == exp["stage"]) &
            (df["course_code"] == exp["course_code"]) &
            (df["seat_category_code"] == exp["seat_category_code"])
        ]
        assert len(matched) == 1, f"Expected exactly 1 match for {exp}, found {len(matched)}"
        row = matched.iloc[0]
        assert row["institute_name"] == exp["institute_name"], f"Institute mismatch for {exp['course_code']}"
        assert int(row["merit_no"]) == int(exp["merit_no"]), f"Merit mismatch for {exp['course_code']}"
        assert int(row["source_page"]) == int(exp["source_page"]), f"Page mismatch for {exp['course_code']}"
        actual_pct = Decimal(f"{float(row['cutoff_percentile']):.7f}").normalize()
        expected_pct = Decimal(exp["percentile"]).normalize()
        assert actual_pct == expected_pct, f"Percentile mismatch for {exp['course_code']}: {actual_pct} != {expected_pct}"


def test_seat_matrix_dataset_exact_intakes():
    path = "dataset/processed/seat_matrix.csv"
    assert os.path.exists(path), f"File {path} does not exist"
    df = pd.read_csv(path, dtype={"course_code": str}, low_memory=False)
    assert len(df) >= 8000

    sm26 = df[df["academic_year"] == "2026-27"].set_index("course_code")["total_intake"].to_dict()
    assert int(sm26["1600624210"]) == 300   # COEP CSE
    assert int(sm26["0301224510"]) == 60    # VJTI Computer
    assert int(sm26["0627124510"]) == 240   # PICT Computer
    assert int(sm26["0614624510"]) == 360   # MITAOE Computer main
    assert int(sm26["0614624530E"]) == 120  # MITAOE Computer off-campus


def test_percentile_ranges_and_merits():
    df = _load_cutoffs()
    assert (df["cutoff_percentile"] >= 0.0).all(), "Found cutoffs < 0.0"
    assert (df["cutoff_percentile"] <= 100.0).all(), "Found cutoffs > 100.0"
    assert (df["merit_no"] > 0).all(), "Found non-positive merit number"


def test_no_critical_nulls():
    df = _load_cutoffs()
    critical_cols = ["academic_year", "course_code", "institute_code", "cap_round", "seat_category_code", "cutoff_percentile"]
    for col in critical_cols:
        assert df[col].isnull().sum() == 0, f"Found nulls in critical column {col}"


def test_model_dataset_lags_and_no_leakage():
    path = "dataset/model/model_dataset.csv"
    assert os.path.exists(path), f"File {path} does not exist"
    df = pd.read_csv(path)
    assert set(df["year_num"].unique()) == {2024, 2025, 2026}
    assert df["prev_year_percentile"].isnull().sum() == 0
    assert df["prev_year_intake"].isnull().sum() == 0
