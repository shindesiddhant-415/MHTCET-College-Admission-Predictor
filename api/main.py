"""
FastAPI Backend for AI-Based MHT-CET Admission Prediction and Personalized Recommendation System.
Provides RESTful endpoints for the React frontend.
"""

import os
import json
import joblib
import pandas as pd
import numpy as np
from typing import List, Optional
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from src.recommendations.recommendation_engine import MHTCETRecommender

# Initialize FastAPI application
app = FastAPI(
    title="MHT-CET Admission Prediction & Recommendation API",
    description="Machine Learning REST API powering the React frontend for Maharashtra Engineering Admissions.",
    version="2.0.0"
)

# Enable CORS for local React development (e.g. Vite default port 5173, 3000, 8000)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Initialize recommender instance (loads model & CSVs once at startup)
recommender = MHTCETRecommender()

# In-memory cache of read-only datasets & artifacts to avoid per-request disk I/O at scale
_CUTOFFS_DF = recommender.df_cut
_SEAT_MATRIX_DF = recommender.df_sm.copy()
# Derive authoritative institute_code from 10-digit course_code and map verified institute_name
_INST_NAME_MAP = (
    _CUTOFFS_DF[["institute_code", "institute_name"]]
    .drop_duplicates()
    .set_index("institute_code")["institute_name"]
    .to_dict()
)
_SEAT_MATRIX_DF["institute_code"] = (
    _SEAT_MATRIX_DF["course_code"].astype(str).str.zfill(10).str[:5].astype(int)
)
_SEAT_MATRIX_DF["institute_name"] = _SEAT_MATRIX_DF["institute_code"].map(_INST_NAME_MAP).fillna(
    _SEAT_MATRIX_DF["institute_name"]
)
with open("models/model_metadata.json", "r") as _f:
    _MODEL_META = json.load(_f)
_ERROR_BREAKDOWNS = {}
if os.path.exists("results/error_breakdowns.json"):
    with open("results/error_breakdowns.json", "r") as _eb_f:
        _ERROR_BREAKDOWNS = json.load(_eb_f)
_MODEL_COMP_DF = pd.read_csv("results/model_comparison.csv")
_MANIFEST_DF = pd.read_csv("docs/source_manifest.csv")
_QUALITY_DF = pd.read_csv("dataset/processed/data_quality_report.csv")
_OVERVIEW_CACHE = {
    "total_records": int(len(_CUTOFFS_DF)),
    "total_colleges": int(_CUTOFFS_DF["institute_code"].nunique()),
    "total_branches": int(_CUTOFFS_DF["branch_name"].nunique()),
    "total_categories": int(_CUTOFFS_DF["seat_category_code"].nunique()),
    "best_model_name": _MODEL_META["best_model_name"],
    "validation_mae": _MODEL_META["validation_mae"],
    "validation_rmse": _MODEL_META["validation_rmse"],
    "validation_r2": _MODEL_META["validation_r2"],
    "competitive_tier_val_mae": _MODEL_META.get("competitive_tier_val_mae"),
    "test_mae": _MODEL_META.get("test_mae", _MODEL_META["validation_mae"]),
    "test_rmse": _MODEL_META.get("test_rmse", _MODEL_META["validation_rmse"]),
    "test_r2": _MODEL_META.get("test_r2", _MODEL_META["validation_r2"]),
    "uncertainty_80pct_interval": _MODEL_META.get("uncertainty_80pct_interval"),
    "forecast_year": _MODEL_META["forecast_year"],
    "recommendation_margin": _MODEL_META["recommendation_margin"],
    "year_distribution": {str(k): int(v) for k, v in _CUTOFFS_DF["academic_year"].value_counts().to_dict().items()},
    "branch_distribution": {str(k): int(v) for k, v in _CUTOFFS_DF["branch_name"].value_counts().head(20).to_dict().items()}
}

# Mount results directory to serve diagnostic plots
if os.path.exists("results"):
    app.mount("/results", StaticFiles(directory="results"), name="results")

# Request / Response Schemas
class RecommendationRequest(BaseModel):
    student_percentile: float = Field(..., ge=0.0, le=100.0, description="MHT-CET PCM percentile")
    seat_category: str = Field(..., description="Official seat category code (e.g., GOPENS, GOBCS, TFWS)")
    seat_pool: str = Field(default="All Eligible Pools", description="Seat pool (All Eligible Pools, State Level, Home University, etc.)")
    preferred_branches: Optional[List[str]] = Field(default=None, description="List of preferred branch names")
    preferred_regions: Optional[List[str]] = Field(default=None, description="List of preferred regions/cities")
    cap_round: int = Field(default=1, ge=1, le=4, description="Target CAP admission round")
    top_n: int = Field(default=30, ge=5, le=100, description="Maximum shortlisted options")
    gender: str = Field(default="All", description="Candidate gender eligibility (All, Male, Female)")
    home_university: str = Field(default="Not Specified (State/All)", description="Candidate Home University")
    is_ews: bool = Field(default=False, description="Eligible for EWS seats")
    is_tfws: bool = Field(default=False, description="Eligible for TFWS seats")
    is_pwd: bool = Field(default=False, description="Eligible for PwD seats")
    is_defence: bool = Field(default=False, description="Eligible for Defence seats")
    include_minority: bool = Field(default=False, description="Include Linguistic/Religious Minority seats")

@app.get("/api/health")
def health_check():
    return {"status": "ok", "app": "MHT-CET React+FastAPI Prediction Service"}

@app.get("/api/overview")
def get_overview():
    """Return high-level dataset and model KPI statistics for the dashboard."""
    return _OVERVIEW_CACHE

@app.get("/api/filters")
def get_filter_options():
    """Return list of supported categories, pools, branches, regions, universities, and colleges."""
    return {
        "categories": recommender.get_supported_categories(),
        "pools": recommender.get_supported_pools(),
        "branches": recommender.get_supported_branches(),
        "regions": recommender.get_supported_regions(),
        "universities": recommender.get_supported_universities(),
        "colleges": recommender.get_supported_colleges()
    }

@app.post("/api/recommend")
def get_recommendations(req: RecommendationRequest):
    """Generate personalized college options categorized into Safer, Moderate, Reach."""
    try:
        results = recommender.recommend(
            student_percentile=req.student_percentile,
            seat_category=req.seat_category,
            seat_pool=req.seat_pool,
            preferred_branches=req.preferred_branches,
            preferred_regions=req.preferred_regions,
            cap_round=req.cap_round,
            top_n=req.top_n,
            gender=req.gender,
            home_university=req.home_university,
            is_ews=req.is_ews,
            is_tfws=req.is_tfws,
            is_pwd=req.is_pwd,
            is_defence=req.is_defence,
            include_minority=req.include_minority
        )
        return results
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Internal prediction error: {str(e)}")

@app.get("/api/trends")
def get_trends(
    institutes: Optional[List[str]] = Query(default=None),
    branches: Optional[List[str]] = Query(default=None),
    category: str = "GOPENS"
):
    """Return historical cutoff trends across academic years and CAP rounds."""
    df = _CUTOFFS_DF

    # Filter by category (prefer Stage I to avoid inflating averages with Stage VII/non-Stage I)
    sub = df[df["seat_category_code"] == category]
    if "stage_code" in sub.columns:
        st1 = sub[sub["stage_code"] == "I"]
        if not st1.empty:
            sub = st1

    if institutes:
        sub = sub[sub["institute_name"].isin(institutes)]
    if branches:
        sub = sub[sub["branch_name"].isin(branches)]

    # Multi-year round 1 trends
    round1 = sub[sub["cap_round"] == 1]
    yearly = (
        round1.groupby(["academic_year", "institute_name", "branch_name"], observed=True)["cutoff_percentile"]
        .mean()
        .reset_index()
        .dropna(subset=["cutoff_percentile"])
    )

    # Round-wise progression (average drop)
    round_drop = (
        sub.groupby(["cap_round", "institute_name"], observed=True)["cutoff_percentile"]
        .mean()
        .reset_index()
        .dropna(subset=["cutoff_percentile"])
    )

    return {
        "yearly_trends": json.loads(yearly.to_json(orient="records")),
        "round_progression": json.loads(round_drop.to_json(orient="records"))
    }

@app.get("/api/model-performance")
def get_model_performance():
    """Return benchmarking leaderboard, error breakdowns, and diagnostic metadata."""
    return {
        "leaderboard": json.loads(_MODEL_COMP_DF.to_json(orient="records")),
        "metadata": _MODEL_META,
        "error_breakdowns": _ERROR_BREAKDOWNS,
        "plots": {
            "actual_vs_predicted": "/results/actual_vs_predicted.png",
            "error_distribution": "/results/error_distribution.png",
            "model_comparison_bar": "/results/model_comparison_bar.png",
            "feature_importance": "/results/feature_importance.png",
            "eda_cutoff_distribution": "/results/eda_cutoff_distribution.png",
            "eda_branch_boxplot": "/results/eda_branch_boxplot.png",
            "eda_year_trend": "/results/eda_year_trend.png"
        }
    }

@app.get("/api/compare")
def compare_colleges(
    institutes: List[str] = Query(...),
    branch: str = Query(...),
    category: str = Query("GOPENS")
):
    """Side-by-side cutoff comparison and sanctioned intake breakdown preserving distinct choice codes."""
    df_cut = _CUTOFFS_DF
    df_sm = _SEAT_MATRIX_DF

    cut_sub = df_cut[
        (df_cut["institute_name"].isin(institutes)) &
        (df_cut["branch_name"] == branch) &
        (df_cut["seat_category_code"] == category) &
        (df_cut["cap_round"] == 1)
    ]
    if "stage_code" in cut_sub.columns:
        st1 = cut_sub[cut_sub["stage_code"] == "I"]
        if not st1.empty:
            cut_sub = st1
    cut_sub = cut_sub.sort_values(by=["academic_year", "institute_name", "course_code"])

    # Preserve distinct choice codes (e.g., MITAOE 0614624510 vs 0614624530E) rather than collapsing by institute_name
    sm_sub = (
        df_sm[
            (df_sm["institute_name"].isin(institutes)) &
            (df_sm["branch_name"] == branch) &
            (df_sm["academic_year"] == "2026-27")
        ]
        .copy()
    )
    sm_sub["course_code"] = sm_sub["course_code"].astype(str).str.zfill(10)
    sm_sub = sm_sub.drop_duplicates(subset=["course_code"], keep="first").sort_values(
        by=["institute_name", "course_code"]
    )

    cut_records = json.loads(cut_sub[["academic_year", "course_code", "institute_name", "cutoff_percentile"]].to_json(orient="records"))
    intake_cols = [
        c for c in [
            "course_code", "institute_name", "total_intake", "state_seats",
            "minority_seats", "all_india_seats", "institute_seats", "ews_seats", "tfws_seats"
        ] if c in sm_sub.columns
    ]

    return {
        "cutoffs": cut_records,
        "intake": json.loads(sm_sub[intake_cols].to_json(orient="records"))
    }

@app.get("/api/manifest")
def get_manifest():
    """Return source documents manifest and data quality report."""
    return {
        "manifest": json.loads(_MANIFEST_DF.to_json(orient="records")),
        "quality_report": json.loads(_QUALITY_DF.to_json(orient="records"))
    }

# Mount React production build if available
dist_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "frontend", "dist")
if os.path.exists(dist_dir):
    app.mount("/", StaticFiles(directory=dist_dir, html=True), name="frontend")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("api.main:app", host="127.0.0.1", port=8000, reload=True)

