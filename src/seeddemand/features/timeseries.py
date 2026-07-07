from __future__ import annotations

import numpy as np
import pandas as pd

from seeddemand.config import COL


def monthly_series(
    comex: pd.DataFrame,
    product_code: int,
    flow: str = "export",
    partner: str | None = None,
    target: str = COL.value_usd,
) -> pd.Series:
    mask = (comex[COL.product_code] == product_code) & (comex[COL.flow] == flow)
    if partner is not None:
        mask &= comex[COL.partner] == partner
    subset = comex.loc[mask]
    series = subset.groupby(COL.date)[target].sum().asfreq("MS", fill_value=0)
    series.name = target
    return series


def add_lags(frame: pd.DataFrame, column: str, lags: tuple[int, ...]) -> pd.DataFrame:
    if any(lag < 1 for lag in lags):
        raise ValueError(f"lags devem ser >= 1 (anti-vazamento); recebido {lags}")
    out = frame.copy()
    for lag in lags:
        out[f"{column}_lag{lag}"] = out[column].shift(lag)
    return out


def add_rolling(frame: pd.DataFrame, column: str, windows: tuple[int, ...]) -> pd.DataFrame:
    out = frame.copy()
    past = out[column].shift(1)
    for window in windows:
        out[f"{column}_rmean{window}"] = past.rolling(window, min_periods=window).mean()
        out[f"{column}_rstd{window}"] = past.rolling(window, min_periods=window).std()
    return out


def add_calendar(frame: pd.DataFrame) -> pd.DataFrame:
    if not isinstance(frame.index, pd.DatetimeIndex):
        raise TypeError("add_calendar exige DatetimeIndex mensal")
    out = frame.copy()
    month = out.index.month
    out["month_sin"] = np.sin(2 * np.pi * month / 12)
    out["month_cos"] = np.cos(2 * np.pi * month / 12)
    out["quarter"] = out.index.quarter
    out["year_index"] = out.index.year - int(out.index.year.min())
    return out
