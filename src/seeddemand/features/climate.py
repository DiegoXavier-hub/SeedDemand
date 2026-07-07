from __future__ import annotations

import pandas as pd

from seeddemand.config import COL

CLIMATE_METRICS = {
    "T2M": "mean",
    "T2M_MIN": "min",
    "T2M_MAX": "max",
    "PRECTOTCORR": "sum",
    "ALLSKY_SFC_SW_DWN": "mean",
    "RH2M": "mean",
}


def monthly_climate(clima_daily: pd.DataFrame) -> pd.DataFrame:
    month = clima_daily[COL.date].dt.to_period("M").dt.to_timestamp()
    grouped = (
        clima_daily.assign(**{COL.date: month})
        .groupby([COL.location, COL.date])
        .agg({**CLIMATE_METRICS, "hemisphere": "first"})
        .reset_index()
    )
    return grouped.rename(
        columns={
            "T2M": "t2m_mean",
            "T2M_MIN": "t2m_min",
            "T2M_MAX": "t2m_max",
            "PRECTOTCORR": "precip_mm",
            "ALLSKY_SFC_SW_DWN": "radiation_mj_m2",
            "RH2M": "rh_pct",
        }
    )


def lagged_climate_features(
    clima_daily: pd.DataFrame,
    locations: tuple[str, ...] = ("Uberlandia_MG_BR", "Petrolina_PE_BR"),
    lag_months: int = 6,
) -> pd.DataFrame:
    if lag_months < 1:
        raise ValueError("lag_months deve ser >= 1 (clima futuro seria vazamento)")

    monthly = monthly_climate(clima_daily)
    monthly = monthly[monthly[COL.location].isin(locations)]

    frames = []
    for location, block in monthly.groupby(COL.location):
        prefix = str(location).lower()
        values = (
            block.set_index(COL.date)
            .drop(columns=[COL.location, "hemisphere"])
            .add_prefix(f"{prefix}_")
            .add_suffix(f"_lag{lag_months}")
            .shift(lag_months, freq="MS")
        )
        frames.append(values)
    return pd.concat(frames, axis=1).sort_index()
