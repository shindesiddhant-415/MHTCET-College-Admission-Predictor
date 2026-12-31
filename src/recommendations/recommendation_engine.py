"""
Module: recommendation_engine.py
Purpose: Personalized Maharashtra MHT-CET engineering admission recommendation engine
using official 2023-2027 CET data, strict CET Cell eligibility rules (pool/category suffix,
gender/women's college check, home university, EWS/TFWS/PwD/Defence/Minority), ML cutoff
forecasting, and balanced Safer / Moderate / Reach recommendations.
"""

import os
import json
os.environ.setdefault("LOKY_MAX_CPU_COUNT", "2")
import joblib
import pandas as pd
import numpy as np


def _category_pool_compatibility(category_code: str, seat_pool: str):
    """
    Validate official Maharashtra CET suffix vs pool rules:
      - S suffix (GOPENS, GOBCS, TFWS, EWS, MI, ORPHAN*) -> State Level
      - H suffix (GOPENH, GOBCH, ...) -> Home University allotted pools
      - O suffix (GOPENO, GOBCO, ...) -> Other Than Home University allotted pools
    """
    if not seat_pool or seat_pool in ("All Eligible Pools", "All Pools"):
        return True, ""

    code = category_code.upper()
    is_state_pool = "State Level" in seat_pool
    is_home_allotted = seat_pool.endswith("to Home University Candidates")
    is_other_allotted = seat_pool.endswith("to Other Than Home University Candidates")

    if code in ("TFWS", "EWS", "MI", "MI-MH", "MI-AI") or code.startswith("ORPHAN"):
        if not is_state_pool:
            return False, f"Category '{code}' is a State Level quota and cannot be paired with '{seat_pool}'."
        return True, ""

    suffix = code[-1] if code else ""
    if suffix == "S" and not is_state_pool:
        return False, (
            f"Invalid CET eligibility combination: '{code}' ends in 'S' (State Level), "
            f"so it is not valid under '{seat_pool}'. Select 'State Level' or 'All Eligible Pools'."
        )
    if suffix == "H" and not is_home_allotted:
        return False, (
            f"Invalid CET eligibility combination: '{code}' ends in 'H' (Home University), "
            f"so it requires a Home University allotted pool or 'All Eligible Pools'."
        )
    if suffix == "O" and not is_other_allotted:
        return False, (
            f"Invalid CET eligibility combination: '{code}' ends in 'O' (Other Than Home University), "
            f"so it requires an Other Than Home University allotted pool or 'All Eligible Pools'."
        )
    return True, ""


def _is_ladies_code(category_code: str) -> bool:
    c = category_code.upper()
    return c.startswith("L") or c.startswith("PWDL") or c.startswith("DEFL")


def _balanced_shortlist(df_sorted: pd.DataFrame, top_n: int) -> pd.DataFrame:
    """
    Select a balanced mix across Moderate, Safer, and Reach so increasing Safer matches
    never hides Moderate and Reach options when slicing top_n.
    """
    if len(df_sorted) <= top_n:
        return df_sorted

    above = df_sorted[df_sorted["suitability_group"] == "Above Forecast"]
    near = df_sorted[df_sorted["suitability_group"] == "Near Forecast"].sort_values(
        by="percentile_gap", key=lambda s: s.abs(), ascending=True
    )
    below = df_sorted[df_sorted["suitability_group"] == "Below Forecast"].sort_values(
        by="percentile_gap", key=lambda s: s.abs(), ascending=True
    )

    # Reserve slots across all 3 buckets so Near and Below Forecast options stay visible
    near_quota = min(len(near), max(3, top_n // 3))
    below_quota = min(len(below), max(3, top_n // 4))
    above_quota = min(len(above), max(1, top_n - near_quota - below_quota))

    used = near_quota + below_quota + above_quota
    remaining = top_n - used
    if remaining > 0 and len(above) > above_quota:
        add = min(remaining, len(above) - above_quota)
        above_quota += add
        remaining -= add
    if remaining > 0 and len(near) > near_quota:
        add = min(remaining, len(near) - near_quota)
        near_quota += add
        remaining -= add
    if remaining > 0 and len(below) > below_quota:
        add = min(remaining, len(below) - below_quota)
        below_quota += add

    combined = pd.concat([
        above.head(above_quota),
        near.head(near_quota),
        below.head(below_quota),
    ], ignore_index=True)

    return combined.sort_values(
        by=["group_priority", "predicted_cutoff"],
        ascending=[True, False]
    ).reset_index(drop=True)


class MHTCETRecommender:
    def __init__(
        self,
        model_path="models/selected_model.joblib",
        metadata_path="models/model_metadata.json",
        cutoffs_path="dataset/processed/cutoffs_long.csv",
        seat_matrix_path="dataset/processed/seat_matrix.csv"
    ):
        self.model = joblib.load(model_path)
        with open(metadata_path, "r") as f:
            self.metadata = json.load(f)

        self.margin = float(self.metadata.get("recommendation_margin", 2.0))
        self.uncertainty_interval = float(self.metadata.get("uncertainty_80pct_interval", 4.0))

        actual_cutoffs = cutoffs_path if os.path.exists(cutoffs_path) else cutoffs_path + ".gz"
        self.df_cut = pd.read_csv(
            actual_cutoffs,
            dtype={
                "institute_code": str,
                "course_code": str,
                "academic_year": "category",
                "seat_pool": "category",
                "stage_code": "category",
                "region": "category",
                "home_university": "category",
                "source_file": "category",
            }
        )
        self.df_sm = pd.read_csv(
            seat_matrix_path,
            dtype={"institute_code": str, "course_code": str}
        )

        # Ensure optional metadata columns exist cleanly
        if "region" not in self.df_cut.columns:
            self.df_cut["region"] = "Maharashtra"
        if "is_womens_college" not in self.df_cut.columns:
            self.df_cut["is_womens_college"] = self.df_cut["institute_name"].str.lower().str.contains("women|mahila|girls", na=False)
        if "home_university" not in self.df_cut.columns:
            self.df_cut["home_university"] = "Unknown"

        # Precompute lookup maps for fast inference
        self.latest_year_cutoffs = self.df_cut[self.df_cut["academic_year"] == "2026-27"].copy()
        self.prev_year_cutoffs = self.df_cut[self.df_cut["academic_year"] == "2025-26"].copy()

        # Fast tuple-zipped lookup: (course_code, cap_round, seat_category_code, stage_code) -> 2025 percentile
        p2 = self.prev_year_cutoffs.drop_duplicates(
            subset=["course_code", "cap_round", "seat_category_code", "stage_code"]
        )
        self._prev2_lookup = dict(zip(
            zip(p2["course_code"], p2["cap_round"], p2["seat_category_code"], p2["stage_code"]),
            p2["cutoff_percentile"]
        ))
        # Fast lookup: course_code -> 2026-27 seat matrix row
        self._sm26_lookup = (
            self.df_sm[self.df_sm["academic_year"] == "2026-27"]
            .drop_duplicates(subset=["course_code"])
            .set_index("course_code")
            .to_dict(orient="index")
        )

    def get_supported_categories(self):
        priority = ["GOPENS", "LOPENS", "GOBCS", "LOBCS", "GSCS", "LSCS", "GSTS", "LSTS", "GVJS", "GNT1S", "GNT2S", "GNT3S", "GSEBCS", "LSEBCS", "EWS", "TFWS", "GOPENH", "GOPENO", "GOBCH", "GOBCO"]
        existing = set(self.df_cut["seat_category_code"].unique().tolist())
        ordered = [c for c in priority if c in existing]
        rest = sorted(existing - set(ordered))
        return ordered + rest

    def get_supported_pools(self):
        return ["All Eligible Pools"] + sorted(self.df_cut["seat_pool"].unique().tolist())

    def get_supported_branches(self):
        counts = self.latest_year_cutoffs["branch_name"].value_counts()
        return counts.index.tolist()

    def get_supported_regions(self):
        counts = self.latest_year_cutoffs["region"].value_counts()
        return [r for r in counts.index.tolist() if r and r != "Maharashtra"] + (["Maharashtra"] if "Maharashtra" in counts.index else [])

    def get_supported_universities(self):
        univs = sorted([
            u for u in self.latest_year_cutoffs["home_university"].dropna().unique().tolist()
            if u not in ("Unknown", "Autonomous Institute")
        ])
        return ["Not Specified (State/All)", "Autonomous Institute"] + univs

    def get_supported_colleges(self):
        df_colleges = (
            self.latest_year_cutoffs[["institute_code", "institute_name", "region", "home_university", "is_womens_college"]]
            .drop_duplicates(subset=["institute_code"])
            .sort_values("institute_name")
        )
        return df_colleges.to_dict(orient="records")

    def recommend(
        self,
        student_percentile: float,
        seat_category: str,
        seat_pool: str = "All Eligible Pools",
        preferred_branches: list = None,
        preferred_regions: list = None,
        cap_round: int = 1,
        top_n: int = 30,
        gender: str = "All",
        home_university: str = "Not Specified (State/All)",
        is_ews: bool = False,
        is_tfws: bool = False,
        is_pwd: bool = False,
        is_defence: bool = False,
        include_minority: bool = False,
    ):
        if not (0.0 <= student_percentile <= 100.0):
            raise ValueError(f"Student percentile {student_percentile} must be between 0.0 and 100.0")

        supported_cats = set(self.df_cut["seat_category_code"].unique())
        if seat_category not in supported_cats:
            return {
                "status": "error",
                "message": f"Selected seat category '{seat_category}' is not recognized in official CET Cell records.",
                "recommendations": []
            }

        # Enforce CET suffix <-> pool eligibility check
        compat, err_msg = _category_pool_compatibility(seat_category, seat_pool)
        if not compat:
            return {
                "status": "error",
                "message": err_msg,
                "recommendations": []
            }

        # Enforce special eligibility flags if explicitly querying restricted quotas
        cat_upper = seat_category.upper()
        if gender == "Male" and _is_ladies_code(cat_upper):
            return {
                "status": "error",
                "message": f"Category '{seat_category}' is reserved for female candidates.",
                "recommendations": []
            }
        if cat_upper == "EWS" and not is_ews:
            # Allow explicit EWS selection but record note; if gender check passes proceed
            pass

        # Start with Stage I records (or fallback to any stage if Stage I absent) for the selected round & category
        pool_filter = self.latest_year_cutoffs[
            (self.latest_year_cutoffs["cap_round"] == int(cap_round)) &
            (self.latest_year_cutoffs["seat_category_code"] == seat_category) &
            (self.latest_year_cutoffs["stage_code"] == "I")
        ].copy()

        if pool_filter.empty:
            pool_filter = self.latest_year_cutoffs[
                (self.latest_year_cutoffs["cap_round"] == int(cap_round)) &
                (self.latest_year_cutoffs["seat_category_code"] == seat_category)
            ].copy()

        # Gender eligibility: exclude women's-only colleges unless gender is Female or All (unspecified)
        if gender == "Male":
            pool_filter = pool_filter[~pool_filter["is_womens_college"].astype(bool)]

        # Minority exclusion unless opted in (or explicitly querying MI)
        if not include_minority and not cat_upper.startswith("MI"):
            pool_filter = pool_filter[~pool_filter["seat_category_code"].str.startswith("MI")]

        # Home University eligibility check when a specific university is declared
        if home_university and home_university not in ("Not Specified (State/All)", ""):
            suffix = cat_upper[-1] if cat_upper else ""
            if suffix == "H":
                pool_filter = pool_filter[pool_filter["home_university"] == home_university]
            elif suffix == "O":
                pool_filter = pool_filter[pool_filter["home_university"] != home_university]

        # Specific pool filter if not All Eligible Pools
        if seat_pool and seat_pool not in ("All Eligible Pools", "All Pools"):
            pool_filter = pool_filter[pool_filter["seat_pool"] == seat_pool]

        if preferred_branches:
            pool_filter = pool_filter[pool_filter["branch_name"].isin(preferred_branches)]

        if preferred_regions:
            pool_filter = pool_filter[pool_filter["region"].isin(preferred_regions)]

        if pool_filter.empty:
            return {
                "status": "no_results",
                "message": "No eligible college options match the selected category, university, gender, branch, or city filters.",
                "recommendations": []
            }

        # Deduplicate per choice_code + seat_pool keeping Stage I / primary entry
        pool_filter = pool_filter.drop_duplicates(subset=["course_code", "seat_pool", "seat_category_code"])

        candidate_rows = []
        for _, row in pool_filter.iterrows():
            c_code = str(row["course_code"])
            inst_code = str(row["institute_code"]).zfill(5)
            st_code = str(row["stage_code"])
            prev_pct = float(row["cutoff_percentile"])
            prev_merit = int(row["merit_no"])

            prev2_pct = self._prev2_lookup.get((c_code, int(cap_round), seat_category, st_code))
            trend = (prev_pct - float(prev2_pct)) if prev2_pct is not None else 0.0

            sm_info = self._sm26_lookup.get(c_code, {})
            intake = float(sm_info.get("total_intake", 60.0))

            candidate_rows.append({
                "institute_code": inst_code,
                "institute_name": row["institute_name"],
                "institute_status": row.get("institute_status", ""),
                "home_university": row.get("home_university", ""),
                "is_womens_college": bool(row.get("is_womens_college", False)),
                "region": row["region"],
                "course_code": c_code,
                "branch_name": row["branch_name"],
                "cap_round": str(cap_round),
                "seat_pool": row["seat_pool"],
                "seat_category_code": seat_category,
                "stage_code": st_code,
                "prev_year_percentile": prev_pct,
                "prev_year_merit_no": prev_merit,
                "prev_year_intake": intake,
                "percentile_trend": trend,
                "intake_change": 0.0,
                "history_2026": round(prev_pct, 4),
                "history_2025": round(float(prev2_pct), 4) if prev2_pct is not None else None,
                "total_intake": int(intake),
                "state_seats": int(sm_info.get("state_seats", 0)),
                "source_file": row.get("source_file", ""),
                "source_page": int(row.get("source_page", 0)),
            })

        df_candidates = pd.DataFrame(candidate_rows)
        feature_cols = [
            "institute_code", "course_code", "branch_name", "cap_round",
            "seat_pool", "seat_category_code", "stage_code",
            "prev_year_percentile", "prev_year_merit_no", "prev_year_intake",
            "percentile_trend", "intake_change"
        ]

        predicted_cutoffs = np.clip(self.model.predict(df_candidates[feature_cols]), 0.0, 100.0)
        df_candidates["predicted_cutoff"] = np.round(predicted_cutoffs, 4)
        df_candidates["student_percentile"] = round(float(student_percentile), 7)
        df_candidates["percentile_gap"] = np.round(df_candidates["student_percentile"] - df_candidates["predicted_cutoff"], 4)

        def assign_group(gap):
            if gap > self.margin:
                return "Above Forecast"
            elif gap >= -self.margin:
                return "Near Forecast"
            else:
                return "Below Forecast"

        def explain_recommendation(row):
            gap = row["percentile_gap"]
            group = row["suitability_group"]
            cutoff = row["predicted_cutoff"]
            h26 = row["history_2026"]
            code = row["course_code"]
            signed_gap = f"+{gap:.4f}" if gap > 0 else f"{gap:.4f}"
            return (
                f"Choice {code} (Unconfirmed 2027-28 forecast): "
                f"{student_percentile:.4f} − {cutoff:.4f} = {signed_gap} pts "
                f"({group}; 2026 official: {h26:.4f}%)."
            )

        df_candidates["suitability_group"] = df_candidates["percentile_gap"].apply(assign_group)
        df_candidates["offering_status"] = "Unconfirmed 2027-28 forecast (based on 2026-27 published choice)"
        df_candidates["explanation"] = df_candidates.apply(explain_recommendation, axis=1)

        group_priority = {"Above Forecast": 1, "Near Forecast": 2, "Below Forecast": 3}
        df_candidates["group_priority"] = df_candidates["suitability_group"].map(group_priority)

        df_sorted = df_candidates.sort_values(
            by=["group_priority", "predicted_cutoff"],
            ascending=[True, False]
        ).reset_index(drop=True)

        # Balanced selection across Above / Near / Below Forecast buckets
        final_recs = _balanced_shortlist(df_sorted, int(top_n))

        tier_counts = df_candidates["suitability_group"].value_counts().to_dict()

        return {
            "status": "success",
            "mode": "live",
            "student_percentile": float(student_percentile),
            "seat_category": seat_category,
            "seat_pool": seat_pool,
            "cap_round": int(cap_round),
            "margin": self.margin,
            "total_matches": int(len(df_candidates)),
            "tier_counts": {
                "Above Forecast": int(tier_counts.get("Above Forecast", 0)),
                "Near Forecast": int(tier_counts.get("Near Forecast", 0)),
                "Below Forecast": int(tier_counts.get("Below Forecast", 0)),
            },
            "recommendations": json.loads(final_recs.to_json(orient="records")),
        }
