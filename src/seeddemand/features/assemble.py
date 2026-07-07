from __future__ import annotations

from dataclasses import dataclass, field

import pandas as pd

from seeddemand.config import COL, NCM_VEGETABLE_SEEDS
from seeddemand.features.climate import lagged_climate_features
from seeddemand.features.timeseries import add_calendar, add_lags, add_rolling, monthly_series


@dataclass(frozen=True)
class FeatureSpec:

    product_code: int = NCM_VEGETABLE_SEEDS
    flow: str = "export"
    partner: str | None = None
    target: str = COL.value_usd
    lags: tuple[int, ...] = (1, 2, 3, 12)
    windows: tuple[int, ...] = (3, 12)
    climate_lag: int = 6
    climate_locations: tuple[str, ...] = field(
        default=("Uberlandia_MG_BR", "Petrolina_PE_BR"), hash=False
    )


DEFAULT_SPEC = FeatureSpec()


def build_feature_matrix(
    comex: pd.DataFrame,
    clima_daily: pd.DataFrame | None = None,
    spec: FeatureSpec = DEFAULT_SPEC,
) -> tuple[pd.DataFrame, pd.Series]:
    y = monthly_series(
        comex,
        product_code=spec.product_code,
        flow=spec.flow,
        partner=spec.partner,
        target=spec.target,
    )
    frame = y.to_frame()
    frame = add_lags(frame, spec.target, spec.lags)
    frame = add_rolling(frame, spec.target, spec.windows)
    frame = add_calendar(frame)

    if clima_daily is not None:
        climate = lagged_climate_features(
            clima_daily, locations=spec.climate_locations, lag_months=spec.climate_lag
        )
        frame = frame.join(climate, how="left")

    frame = frame.dropna()
    X = frame.drop(columns=[spec.target])
    return X, frame[spec.target]
