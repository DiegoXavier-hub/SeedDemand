from __future__ import annotations

import pandas as pd

RELATIVE_BIAS_THRESHOLD = 0.10


def bias_by_segment(
    forecasts: pd.DataFrame,
    segment_col: str,
    y_true_col: str = "y_true",
    y_pred_col: str = "y_pred",
) -> pd.DataFrame:
    frame = forecasts.assign(erro=forecasts[y_pred_col] - forecasts[y_true_col])
    grouped = frame.groupby(segment_col).agg(
        n=("erro", "size"),
        me=("erro", "mean"),
        nivel_medio=(y_true_col, "mean"),
    )
    grouped["me_relativo"] = grouped["me"] / grouped["nivel_medio"].abs()
    grouped["vies_sistematico"] = grouped["me_relativo"].abs() > RELATIVE_BIAS_THRESHOLD
    return grouped.sort_values("me_relativo", key=abs, ascending=False)


def retraining_trigger(rolling_metric: pd.Series, threshold: float, consecutive: int = 3) -> bool:
    if consecutive < 1:
        raise ValueError("consecutive deve ser >= 1")
    breached = (rolling_metric > threshold).astype(int)
    if len(breached) < consecutive:
        return False
    run = breached.rolling(consecutive).sum()
    return bool((run >= consecutive).any())
