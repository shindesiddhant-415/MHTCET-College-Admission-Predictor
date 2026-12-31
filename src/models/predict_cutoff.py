"""
Module: predict_cutoff.py
Purpose: Estimate next-cycle cutoff percentile for an individual official college choice code.
"""

import os
import json
import joblib
import pandas as pd
import numpy as np


def _load_cutoffs(cutoffs_path="dataset/processed/cutoffs_long.csv"):
    gz_path = cutoffs_path + ".gz"
    target = cutoffs_path if os.path.exists(cutoffs_path) else gz_path
    return pd.read_csv(target, dtype={"institute_code": str, "course_code": str, "cap_round": int})


def predict_single_cutoff(
    institute_code: str,
    course_code: str,
    branch_name: str,
    cap_round: int,
    seat_pool: str,
    seat_category_code: str,
    stage_code: str = "I",
    model_path="models/selected_model.joblib",
    cutoffs_path="dataset/processed/cutoffs_long.csv"
):
    pipeline = joblib.load(model_path)
    df_cut = _load_cutoffs(cutoffs_path)
    norm_code = str(course_code).strip()
    if len(norm_code) == 9 and norm_code.isdigit():
        norm_code = "0" + norm_code

    hist_2026 = df_cut[
        (df_cut["academic_year"] == "2026-27") &
        (df_cut["course_code"] == norm_code) &
        (df_cut["cap_round"] == int(cap_round)) &
        (df_cut["seat_category_code"] == seat_category_code)
    ]

    if hist_2026.empty:
        return {
            "status": "insufficient_data",
            "message": "Insufficient official historical data available for this choice code and category."
        }

    prev_pct = float(hist_2026.iloc[0]["cutoff_percentile"])
    prev_merit = int(hist_2026.iloc[0]["merit_no"])

    hist_2025 = df_cut[
        (df_cut["academic_year"] == "2025-26") &
        (df_cut["course_code"] == norm_code) &
        (df_cut["cap_round"] == int(cap_round)) &
        (df_cut["seat_category_code"] == seat_category_code)
    ]

    trend = 0.0
    if not hist_2025.empty:
        trend = prev_pct - float(hist_2025.iloc[0]["cutoff_percentile"])

    features = pd.DataFrame([{
        "institute_code": str(institute_code).zfill(5),
        "course_code": norm_code,
        "branch_name": branch_name,
        "cap_round": str(cap_round),
        "seat_pool": seat_pool,
        "seat_category_code": seat_category_code,
        "stage_code": str(stage_code),
        "prev_year_percentile": prev_pct,
        "prev_year_merit_no": prev_merit,
        "prev_year_intake": 120.0,
        "percentile_trend": trend,
        "intake_change": 0.0
    }])

    pred = float(np.clip(pipeline.predict(features)[0], 0.0, 100.0))
    return {
        "status": "success",
        "predicted_cutoff": round(pred, 4),
        "previous_year_cutoff": round(prev_pct, 4),
        "historical_trend": round(trend, 4),
        "institute_code": str(institute_code).zfill(5),
        "course_code": norm_code,
        "cap_round": int(cap_round),
        "seat_category_code": seat_category_code
    }


if __name__ == "__main__":
    res = predict_single_cutoff(
        institute_code="16006",
        course_code="1600624210",
        branch_name="Computer Science and Engineering",
        cap_round=1,
        seat_pool="State Level",
        seat_category_code="GOPENS"
    )
    print("Sample Single Prediction Result:")
    print(json.dumps(res, indent=2))
