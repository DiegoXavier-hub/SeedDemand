from __future__ import annotations

import logging

import pandas as pd

from seeddemand.models.base import future_index

logging.getLogger("cmdstanpy").setLevel(logging.WARNING)
logging.getLogger("prophet").setLevel(logging.WARNING)


class ProphetForecaster:
    def __init__(self, seasonality_mode: str = "multiplicative", name: str = "Prophet") -> None:
        self.seasonality_mode = seasonality_mode
        self.name = name
        self._model = None
        self._y: pd.Series | None = None

    def fit(self, y: pd.Series, X: pd.DataFrame | None = None) -> ProphetForecaster:
        from prophet import Prophet

        self._y = y.copy()
        frame = pd.DataFrame({"ds": y.index, "y": y.to_numpy()})
        self._model = Prophet(
            seasonality_mode=self.seasonality_mode,
            yearly_seasonality=True,
            weekly_seasonality=False,
            daily_seasonality=False,
        )
        self._model.fit(frame)
        return self

    def predict(self, horizon: int, X_future: pd.DataFrame | None = None) -> pd.Series:
        if self._model is None or self._y is None:
            raise RuntimeError("chame fit() antes de predict()")
        idx = future_index(self._y, horizon)
        forecast = self._model.predict(pd.DataFrame({"ds": idx}))
        return pd.Series(forecast["yhat"].to_numpy().clip(min=0.0), index=idx, name=self.name)

    def predict_interval(self, horizon: int) -> pd.DataFrame:
        if self._model is None or self._y is None:
            raise RuntimeError("chame fit() antes de predict()")
        idx = future_index(self._y, horizon)
        forecast = self._model.predict(pd.DataFrame({"ds": idx}))
        return pd.DataFrame(
            {
                "yhat": forecast["yhat"].to_numpy().clip(min=0.0),
                "yhat_lower": forecast["yhat_lower"].to_numpy().clip(min=0.0),
                "yhat_upper": forecast["yhat_upper"].to_numpy().clip(min=0.0),
            },
            index=idx,
        )
