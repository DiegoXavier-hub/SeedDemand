from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import stats

PSI_WARNING = 0.10
PSI_ALERT = 0.20


def psi(reference: pd.Series, production: pd.Series, bins: int = 10) -> float:
    ref = reference.dropna().to_numpy(dtype=float)
    prod = production.dropna().to_numpy(dtype=float)
    if len(ref) < bins or len(prod) == 0:
        raise ValueError("amostras insuficientes para calcular PSI")

    edges = np.unique(np.quantile(ref, np.linspace(0, 1, bins + 1)))
    if len(edges) < 3:
        return 0.0 if np.allclose(prod, ref.mean()) else float("inf")
    edges[0], edges[-1] = -np.inf, np.inf

    ref_share = np.clip(np.histogram(ref, edges)[0] / len(ref), 1e-3, None)
    prod_share = np.clip(np.histogram(prod, edges)[0] / len(prod), 1e-3, None)
    return float(((prod_share - ref_share) * np.log(prod_share / ref_share)).sum())


def ks_test(reference: pd.Series, production: pd.Series) -> tuple[float, float]:
    result = stats.ks_2samp(reference.dropna(), production.dropna())
    return float(result.statistic), float(result.pvalue)


def drift_status(psi_value: float) -> str:
    if psi_value > PSI_ALERT:
        return "alerta"
    if psi_value > PSI_WARNING:
        return "atencao"
    return "ok"


def drift_report(
    reference: pd.DataFrame, production: pd.DataFrame, columns: list[str] | None = None
) -> pd.DataFrame:
    columns = columns or [c for c in reference.columns if c in production.columns]
    rows = []
    for column in columns:
        psi_value = psi(reference[column], production[column])
        ks_stat, ks_p = ks_test(reference[column], production[column])
        rows.append(
            {
                "coluna": column,
                "psi": psi_value,
                "ks_stat": ks_stat,
                "ks_pvalue": ks_p,
                "status": drift_status(psi_value),
            }
        )
    return pd.DataFrame(rows).sort_values("psi", ascending=False, ignore_index=True)
