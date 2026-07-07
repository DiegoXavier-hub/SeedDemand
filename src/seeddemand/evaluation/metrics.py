from __future__ import annotations

import numpy as np
import pandas as pd


def mae(y_true: pd.Series, y_pred: pd.Series) -> float:
    return float((y_true - y_pred).abs().mean())


def rmse(y_true: pd.Series, y_pred: pd.Series) -> float:
    return float(np.sqrt(((y_true - y_pred) ** 2).mean()))


def smape(y_true: pd.Series, y_pred: pd.Series) -> float:
    denominator = (y_true.abs() + y_pred.abs()) / 2
    ratio = (y_true - y_pred).abs() / denominator.replace(0, np.nan)
    return float(100 * ratio.fillna(0).mean())


def seasonal_naive_scale(y_train: pd.Series, period: int = 12) -> float:
    if len(y_train) <= period:
        raise ValueError(f"treino ({len(y_train)}) deve exceder o período ({period})")
    scale = float(
        (y_train.iloc[period:].to_numpy() - y_train.iloc[:-period].to_numpy()).__abs__().mean()
    )
    return scale


def mase(y_true: pd.Series, y_pred: pd.Series, y_train: pd.Series, period: int = 12) -> float:
    scale = seasonal_naive_scale(y_train, period)
    if scale == 0:
        return float("nan")
    return mae(y_true, y_pred) / scale
