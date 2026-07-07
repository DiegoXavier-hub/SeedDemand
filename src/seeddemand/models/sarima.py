from __future__ import annotations

import warnings

import pandas as pd
from statsmodels.tsa.statespace.sarimax import SARIMAX

from seeddemand.models.base import future_index


class SarimaForecaster:
    def __init__(
        self,
        order: tuple[int, int, int] = (1, 0, 1),
        seasonal_order: tuple[int, int, int, int] = (0, 1, 1, 12),
        name: str | None = None,
    ) -> None:
        self.order = order
        self.seasonal_order = seasonal_order
        self.name = name or f"SARIMA{order}x{seasonal_order}"
        self._fitted = None
        self._y: pd.Series | None = None

    def fit(self, y: pd.Series, X: pd.DataFrame | None = None) -> SarimaForecaster:
        self._y = y.copy()
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            model = SARIMAX(
                y,
                order=self.order,
                seasonal_order=self.seasonal_order,
                enforce_stationarity=False,
                enforce_invertibility=False,
            )
            self._fitted = model.fit(disp=False)
        return self

    def predict(self, horizon: int, X_future: pd.DataFrame | None = None) -> pd.Series:
        if self._fitted is None or self._y is None:
            raise RuntimeError("chame fit() antes de predict()")
        forecast = self._fitted.get_forecast(steps=horizon).predicted_mean
        values = forecast.to_numpy().clip(min=0.0)
        return pd.Series(values, index=future_index(self._y, horizon), name=self.name)

    def predict_interval(self, horizon: int, alpha: float = 0.20) -> pd.DataFrame:
        if self._fitted is None or self._y is None:
            raise RuntimeError("chame fit() antes de predict()")
        result = self._fitted.get_forecast(steps=horizon)
        interval = result.conf_int(alpha=alpha)
        out = pd.DataFrame(
            {
                "yhat": result.predicted_mean.to_numpy().clip(min=0.0),
                "yhat_lower": interval.iloc[:, 0].to_numpy().clip(min=0.0),
                "yhat_upper": interval.iloc[:, 1].to_numpy().clip(min=0.0),
            },
            index=future_index(self._y, horizon),
        )
        return out
