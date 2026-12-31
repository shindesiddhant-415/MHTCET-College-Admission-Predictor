"""
Module: residual_model.py
Purpose: Custom scikit-learn compatible residual regression wrapper that forecasts the
year-over-year cutoff shift (delta = y_t - prev_year_percentile) and reconstructs
predicted cutoff = clip(prev_year_percentile + predicted_delta, 0, 100).
Eliminates tree-binning compression at the 95-100 competitive percentile ceiling.
"""

import numpy as np
from sklearn.base import BaseEstimator, RegressorMixin, clone


class ResidualLagRegressor(BaseEstimator, RegressorMixin):
    """Wraps a pipeline/regressor to predict change relative to prev_year_percentile."""

    def __init__(self, pipeline=None, anchor_col="prev_year_percentile"):
        self.pipeline = pipeline
        self.anchor_col = anchor_col

    def fit(self, X, y):
        self.fitted_pipeline_ = clone(self.pipeline)
        anchor = np.asarray(X[self.anchor_col], dtype=float)
        residual_target = np.asarray(y, dtype=float) - anchor
        self.fitted_pipeline_.fit(X, residual_target)
        return self

    def predict(self, X):
        anchor = np.asarray(X[self.anchor_col], dtype=float)
        pred_delta = self.fitted_pipeline_.predict(X)
        return np.clip(anchor + pred_delta, 0.0, 100.0)
