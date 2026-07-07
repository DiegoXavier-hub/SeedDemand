from __future__ import annotations

import pandas as pd

from seeddemand.models.base import future_index


class SeasonalNaive:

    def __init__(self, period: int = 12) -> None:
        self.name = "SeasonalNaive"
        self.period = period
        self._history: pd.Series | None = None

    def fit(self, y: pd.Series, X: pd.DataFrame | None = None) -> SeasonalNaive:
        if len(y) < self.period:
            raise ValueError(f"histórico ({len(y)}) menor que o período sazonal ({self.period})")
        self._history = y.copy()
        return self

    def predict(self, horizon: int, X_future: pd.DataFrame | None = None) -> pd.Series:
        if self._history is None:
            raise RuntimeError("chame fit() antes de predict()")
        last_cycle = self._history.iloc[-self.period :].to_numpy()
        values = [last_cycle[step % self.period] for step in range(horizon)]
        return pd.Series(values, index=future_index(self._history, horizon), name=self.name)
