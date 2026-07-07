from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
from scipy import stats


@dataclass(frozen=True)
class DMResult:
    statistic: float
    p_value: float
    mean_loss_diff: float

    @property
    def significant_5pct(self) -> bool:
        return self.p_value < 0.05


def diebold_mariano(
    errors_a: pd.Series | np.ndarray,
    errors_b: pd.Series | np.ndarray,
    horizon: int = 1,
    loss: str = "abs",
) -> DMResult:
    e_a = np.asarray(errors_a, dtype=float)
    e_b = np.asarray(errors_b, dtype=float)
    if e_a.shape != e_b.shape:
        raise ValueError("séries de erro com tamanhos diferentes")
    n = len(e_a)
    if n < 8:
        raise ValueError(f"amostra pequena demais para o teste DM (n={n})")

    if loss == "abs":
        d = np.abs(e_a) - np.abs(e_b)
    elif loss == "squared":
        d = e_a**2 - e_b**2
    else:
        raise ValueError("loss deve ser 'abs' ou 'squared'")

    d_mean = float(d.mean())
    d_centered = d - d_mean

    max_lag = max(0, horizon - 1)
    variance = float((d_centered**2).mean())
    for lag in range(1, max_lag + 1):
        weight = 1 - lag / (max_lag + 1)
        autocov = float((d_centered[lag:] * d_centered[:-lag]).mean())
        variance += 2 * weight * autocov
    variance = max(variance, 1e-12) / n

    dm_stat = d_mean / np.sqrt(variance)
    correction = np.sqrt((n + 1 - 2 * horizon + horizon * (horizon - 1) / n) / n)
    dm_stat *= correction
    p_value = float(2 * stats.t.sf(abs(dm_stat), df=n - 1))
    return DMResult(statistic=float(dm_stat), p_value=p_value, mean_loss_diff=d_mean)


def dm_matrix(results: pd.DataFrame, horizon: int) -> pd.DataFrame:
    errors = {
        model: (block["y_true"] - block["y_pred"]).to_numpy()
        for model, block in results.sort_values(["origin", "horizon"]).groupby("model")
    }
    models = list(errors)
    grid = pd.DataFrame(index=models, columns=models, dtype=float)
    for a in models:
        for b in models:
            if a != b:
                grid.loc[a, b] = diebold_mariano(errors[a], errors[b], horizon=horizon).p_value
    return grid
