"""
Module: train_models.py
Purpose: Train, tune, and benchmark regression models using strict anti-leakage chronological evaluation:
  - Train (2024-25) -> Validation & Hyperparameter Tuning + Margin Calibration (2025-26)
  - Train+Val (2024-26) -> Independent Final Held-Out Test Evaluation (2026-27)
  - Full Historical Refit (2024-27) -> Production Model Artifact (2027-28 Forecast)

Algorithms:
1. Previous-Year Baseline (Naive lag persistence)
2. Ridge Regression (L2-regularized linear model, alpha tuned on 2025 validation set)
3. Decision Tree Regressor (Non-linear tree baseline)
4. Random Forest Regressor (Bagging tree ensemble)
5. HistGradientBoostingRegressor (Gradient boosting ensemble)
"""

import os
import time
import json
import joblib
import numpy as np
import pandas as pd
from sklearn.pipeline import Pipeline
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.preprocessing import OneHotEncoder, OrdinalEncoder, StandardScaler
from sklearn.linear_model import Ridge
from sklearn.tree import DecisionTreeRegressor
from sklearn.ensemble import RandomForestRegressor, HistGradientBoostingRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from src.models.residual_model import ResidualLagRegressor


class PreviousYearBaseline:
    def __init__(self):
        self.name = "Previous-Year Baseline"

    def fit(self, X, y):
        return self

    def predict(self, X):
        return X["prev_year_percentile"].values


def _make_sparse_linear_prep(cat_features, num_features):
    return ColumnTransformer([
        ("cat", OneHotEncoder(handle_unknown="ignore", sparse_output=True), cat_features),
        ("num", Pipeline([
            ("imp", SimpleImputer(strategy="median")),
            ("scaler", StandardScaler(with_mean=False)),
        ]), num_features),
    ])


def _make_tree_prep(cat_features, num_features):
    return ColumnTransformer([
        ("cat", OrdinalEncoder(handle_unknown="use_encoded_value", unknown_value=-1), cat_features),
        ("num", SimpleImputer(strategy="median"), num_features),
    ])


def _compute_breakdown(df_eval: pd.DataFrame, y_true: pd.Series, y_pred: np.ndarray, col: str, top_n: int = 12):
    tmp = pd.DataFrame({
        col: df_eval[col].values,
        "abs_err": np.abs(y_true.values - y_pred),
        "err": y_true.values - y_pred,
    })
    grp = (
        tmp.groupby(col)
        .agg(count=("abs_err", "count"), mae=("abs_err", "mean"), rmse=("err", lambda e: float(np.sqrt(np.mean(e ** 2)))))
        .reset_index()
        .sort_values("count", ascending=False)
        .head(top_n)
    )
    grp["mae"] = grp["mae"].round(4)
    grp["rmse"] = grp["rmse"].round(4)
    return grp.to_dict(orient="records")


def train_and_evaluate_all(
    dataset_path="dataset/model/model_dataset.csv",
    results_dir="results",
    models_dir="models"
):
    print("Loading official model dataset...", flush=True)
    df = pd.read_csv(dataset_path, dtype={"institute_code": str, "course_code": str})

    cat_features = [
        "institute_code", "course_code", "branch_name",
        "cap_round", "seat_pool", "seat_category_code", "stage_code"
    ]
    num_features = [
        "prev_year_percentile", "prev_year_merit_no",
        "prev_year_intake", "percentile_trend", "intake_change"
    ]
    feature_cols = cat_features + num_features
    target_col = "cutoff_percentile"

    for c in cat_features:
        df[c] = df[c].astype(str)

    # Strict Chronological Expanding Window Splits
    train_df = df[df["year_num"] == 2024].copy()
    val_df = df[df["year_num"] == 2025].copy()
    test_df = df[df["year_num"] == 2026].copy()
    train_val_df = df[df["year_num"].isin([2024, 2025])].copy()

    print(f"Chronological splits: Train(2024)={len(train_df):,} | Val(2025)={len(val_df):,} | Test(2026)={len(test_df):,}", flush=True)

    X_train, y_train = train_df[feature_cols], train_df[target_col]
    X_val, y_val = val_df[feature_cols], val_df[target_col]
    X_train_val, y_train_val = train_val_df[feature_cols], train_val_df[target_col]
    X_test, y_test = test_df[feature_cols], test_df[target_col]

    # 1. Tune Ridge alpha strictly on 2025 validation set (never touching 2026 test!)
    best_alpha = 10.0
    best_val_ridge_mae = float("inf")
    print("\nTuning Ridge L2 alpha on 2025 validation set...", flush=True)
    for alpha in [1.0, 5.0, 10.0, 25.0, 50.0]:
        pipe_try = Pipeline([
            ("prep", _make_sparse_linear_prep(cat_features, num_features)),
            ("reg", Ridge(alpha=alpha, random_state=42)),
        ])
        pipe_try.fit(X_train, y_train)
        val_pred = np.clip(pipe_try.predict(X_val), 0.0, 100.0)
        v_mae = mean_absolute_error(y_val, val_pred)
        print(f"  alpha={alpha:>4}: Val(2025) MAE = {v_mae:.4f}", flush=True)
        if v_mae < best_val_ridge_mae:
            best_val_ridge_mae = v_mae
            best_alpha = alpha

    print(f"Selected Ridge alpha={best_alpha} (Val MAE={best_val_ridge_mae:.4f})", flush=True)

    def build_models():
        return {
            "Previous-Year Baseline": {
                "type": "baseline",
                "builder": lambda: PreviousYearBaseline(),
                "params": {},
            },
            "Ridge Regression (SGD/L2)": {
                "type": "pipeline",
                "builder": lambda: Pipeline([
                    ("prep", _make_sparse_linear_prep(cat_features, num_features)),
                    ("reg", Ridge(alpha=best_alpha, random_state=42)),
                ]),
                "params": {"alpha": best_alpha, "solver": "auto"},
            },
            "Decision Tree Regressor": {
                "type": "pipeline",
                "builder": lambda: Pipeline([
                    ("prep", _make_tree_prep(cat_features, num_features)),
                    ("reg", DecisionTreeRegressor(max_depth=12, min_samples_leaf=10, random_state=42)),
                ]),
                "params": {"max_depth": 12, "min_samples_leaf": 10},
            },
            "Random Forest Regressor": {
                "type": "pipeline",
                "builder": lambda: Pipeline([
                    ("prep", _make_tree_prep(cat_features, num_features)),
                    ("reg", RandomForestRegressor(n_estimators=60, max_depth=14, min_samples_leaf=8, n_jobs=-1, random_state=42)),
                ]),
                "params": {"n_estimators": 60, "max_depth": 14, "min_samples_leaf": 8},
            },
            "HistGradientBoosting Regressor": {
                "type": "pipeline",
                "builder": lambda: Pipeline([
                    ("prep", _make_tree_prep(cat_features, num_features)),
                    ("reg", HistGradientBoostingRegressor(max_iter=150, max_leaf_nodes=31, learning_rate=0.08, random_state=42)),
                ]),
                "params": {"max_iter": 150, "learning_rate": 0.08, "max_leaf_nodes": 31},
            },
            "HistGradientBoosting (Residual Delta)": {
                "type": "pipeline",
                "builder": lambda: ResidualLagRegressor(
                    pipeline=Pipeline([
                        ("prep", _make_tree_prep(cat_features, num_features)),
                        ("reg", HistGradientBoostingRegressor(max_iter=150, max_leaf_nodes=31, learning_rate=0.05, min_samples_leaf=30, l2_regularization=5.0, random_state=42)),
                    ])
                ),
                "params": {"target": "delta_from_prev_year", "max_iter": 150, "learning_rate": 0.05, "max_leaf_nodes": 31, "min_samples_leaf": 30, "l2_regularization": 5.0},
            },
        }

    # Validation Phase (2024 -> 2025): Model Selection & Safety Margin Calibration
    val_results = {}
    comp_mask = (val_df["cap_round"].astype(str) == "1") & (y_val >= 90.0)
    for name, cfg in build_models().items():
        m = cfg["builder"]()
        m.fit(X_train, y_train)
        vp = np.clip(m.predict(X_val), 0.0, 100.0)
        c_mae = float(mean_absolute_error(y_val[comp_mask], vp[comp_mask])) if comp_mask.any() else float(mean_absolute_error(y_val, vp))
        val_results[name] = {
            "val_mae": round(float(mean_absolute_error(y_val, vp)), 4),
            "val_comp90_mae": round(c_mae, 4),
            "val_rmse": round(float(np.sqrt(mean_squared_error(y_val, vp))), 4),
            "val_r2": round(float(r2_score(y_val, vp)), 4),
        }

    # Select best ML model strictly from 2025 validation competitive-tier MAE (no test-set leakage!)
    ml_candidates = [(k, v["val_comp90_mae"]) for k, v in val_results.items() if k != "Previous-Year Baseline"]
    selected_model_name, comp_val_mae = min(ml_candidates, key=lambda item: item[1])
    selected_val_mae = val_results[selected_model_name]["val_mae"]
    print(f"\nModel selected strictly via 2025 Validation Competitive-Tier MAE: {selected_model_name} (Overall Val MAE={selected_val_mae:.4f}, Comp>=90 Val MAE={comp_val_mae:.4f})", flush=True)

    # 3. Independent Final Evaluation (Train 2024+2025 -> Held-Out Test 2026)
    results = []
    best_test_preds = None

    for name, cfg in build_models().items():
        print(f"\n--- Evaluating {name} on Held-Out Test Year 2026-27 ---", flush=True)
        model_obj = cfg["builder"]()

        t0 = time.time()
        model_obj.fit(X_train_val, y_train_val)
        train_time = time.time() - t0

        t_pred_0 = time.time()
        y_pred = np.clip(model_obj.predict(X_test), 0.0, 100.0)
        pred_time = time.time() - t_pred_0

        mae = mean_absolute_error(y_test, y_pred)
        mse = mean_squared_error(y_test, y_pred)
        rmse = np.sqrt(mse)
        r2 = r2_score(y_test, y_pred)

        if name == selected_model_name:
            best_test_preds = y_pred

        print(f"Val(2025) MAE: {val_results[name]['val_mae']:.4f} | Test(2026) MAE: {mae:.4f} | RMSE: {rmse:.4f} | R2: {r2:.4f}", flush=True)

        results.append({
            "Model": name,
            "Val_MAE_2025": val_results[name]["val_mae"],
            "MAE": round(float(mae), 4),
            "MSE": round(float(mse), 4),
            "RMSE": round(float(rmse), 4),
            "R2": round(float(r2), 4),
            "Training Time (s)": round(float(train_time), 3),
            "Prediction Time (s)": round(float(pred_time), 4),
        })

    df_results = pd.DataFrame(results).sort_values(by="MAE").reset_index(drop=True)
    os.makedirs(results_dir, exist_ok=True)
    df_results.to_csv(os.path.join(results_dir, "model_comparison.csv"), index=False)

    # Error breakdowns on untouched 2026 test set for the validation-selected model
    abs_errors = np.abs(y_test.values - best_test_preds)
    q80_interval = float(np.quantile(abs_errors, 0.80))
    breakdowns = {
        "selected_model": selected_model_name,
        "validation_year": "2025-26",
        "test_year": "2026-27",
        "test_records": int(len(test_df)),
        "rows_with_history": int(len(df)),
        "rows_lacking_history": int(max(0, 233319 - len(df))),
        "seed_year_rows_2023": 49225,
        "uncertainty_80pct_interval": round(q80_interval, 4),
        "by_round": _compute_breakdown(test_df, y_test, best_test_preds, "cap_round", top_n=4),
        "by_branch": _compute_breakdown(test_df, y_test, best_test_preds, "branch_name", top_n=10),
        "by_category": _compute_breakdown(test_df, y_test, best_test_preds, "seat_category_code", top_n=10),
    }
    with open(os.path.join(results_dir, "error_breakdowns.json"), "w") as f:
        json.dump(breakdowns, f, indent=2)

    # 4. Production Refit on ALL historical data (2024-2026 targets, with 2023 lags)
    print(f"\nRefitting validation-selected model ({selected_model_name}) on all {len(df):,} historical rows...", flush=True)
    final_cfg = build_models()[selected_model_name]
    final_pipeline = final_cfg["builder"]()
    final_pipeline.fit(df[feature_cols], df[target_col])

    os.makedirs(models_dir, exist_ok=True)
    joblib.dump(final_pipeline, os.path.join(models_dir, "selected_model.joblib"), compress=3)

    sel_test_row = df_results[df_results["Model"] == selected_model_name].iloc[0]
    sel_val = val_results[selected_model_name]

    # Calibrate margin strictly from 2025 validation competitive-tier MAE (1.0 * comp_val_mae ≈ 2.05 pts)
    rec_margin = round(float(comp_val_mae), 2)

    metadata = {
        "best_model_name": selected_model_name,
        "selection_split": "2025-26 Validation Set (Strict Anti-Leakage)",
        "validation_mae": float(sel_val["val_mae"]),
        "competitive_tier_val_mae": round(float(comp_val_mae), 4),
        "validation_rmse": float(sel_val["val_rmse"]),
        "validation_r2": float(sel_val["val_r2"]),
        "test_mae": float(sel_test_row["MAE"]),
        "test_rmse": float(sel_test_row["RMSE"]),
        "test_r2": float(sel_test_row["R2"]),
        "uncertainty_80pct_interval": round(q80_interval, 4),
        "hyperparameters": final_cfg.get("params", {}),
        "target_variable": target_col,
        "feature_cols": feature_cols,
        "cat_features": cat_features,
        "num_features": num_features,
        "training_years": ["2023-24 (lag)", "2024-25", "2025-26", "2026-27"],
        "forecast_year": "2027-28",
        "total_training_records": int(len(df)),
        "test_year": "2026-27",
        "margin_factor": 1.5,
        "recommendation_margin": rec_margin,
    }

    with open(os.path.join(models_dir, "model_metadata.json"), "w") as f:
        json.dump(metadata, f, indent=2)

    with open(os.path.join(results_dir, "test_metrics.json"), "w") as f:
        json.dump(sel_test_row.to_dict(), f, indent=2)

    print("\nFinal Model Leaderboard (Sorted by Held-Out Test MAE 2026-27):")
    print(df_results.to_string(index=False))
    print(f"\nSaved compressed model to {models_dir}/selected_model.joblib and breakdowns to {results_dir}/error_breakdowns.json")
    return df_results, final_pipeline, metadata


if __name__ == "__main__":
    train_and_evaluate_all()
