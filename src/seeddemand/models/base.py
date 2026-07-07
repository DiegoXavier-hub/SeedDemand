from __future__ import annotations

from typing import Protocol, runtime_checkable

import pandas as pd


@runtime_checkable
class Forecaster(Protocol):

    name: str

    def fit(self, y: pd.Series, X: pd.DataFrame | None = None) -> Forecaster:
        ...

    def predict(self, horizon: int, X_future: pd.DataFrame | None = None) -> pd.Series:
        ...


def future_index(y: pd.Series, horizon: int) -> pd.DatetimeIndex:
    start = y.index[-1] + pd.offsets.MonthBegin(1)
    return pd.date_range(start, periods=horizon, freq="MS")
