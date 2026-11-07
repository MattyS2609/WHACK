"""Small reusable estimators; importable classes keep joblib artifacts portable."""
import numpy as np
from sklearn.base import BaseEstimator, RegressorMixin
from sklearn.utils.validation import check_is_fitted


class PreviousValueRegressor(RegressorMixin, BaseEstimator):
    """Predict the last known value unchanged; use training-target median if unknown.

    This baseline is a real candidate: it can win and be served through the exact
    same API as the learning models. Never fill it from validation/test targets.
    """
    def fit(self, X, y):
        self.fallback_ = float(np.median(np.asarray(y, dtype=float)))
        return self

    def predict(self, X):
        check_is_fitted(self, "fallback_")
        values = X["previous_market_value_in_eur"].to_numpy(dtype=float)
        return np.where(np.isfinite(values), values, self.fallback_)
