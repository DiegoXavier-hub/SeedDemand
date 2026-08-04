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
