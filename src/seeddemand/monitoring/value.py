from __future__ import annotations

from dataclasses import dataclass

MAE_TO_SIGMA = 1.2533


@dataclass(frozen=True)
class ValueEstimate:

    mae_baseline_usd: float
    mae_model_usd: float
    z_service: float
    carrying_rate_yr: float
    sigma_baseline_usd: float
    sigma_model_usd: float
    safety_stock_reduction_usd: float
    annual_saving_usd: float


def accuracy_to_value(
    mae_baseline_usd: float,
    mae_model_usd: float,
    z_service: float = 1.645,
    carrying_rate_yr: float = 0.25,
) -> ValueEstimate:
    if mae_baseline_usd < 0 or mae_model_usd < 0:
        raise ValueError("MAEs devem ser não-negativos")
    sigma_baseline = MAE_TO_SIGMA * mae_baseline_usd
    sigma_model = MAE_TO_SIGMA * mae_model_usd
    reduction = max(0.0, z_service * (sigma_baseline - sigma_model))
    return ValueEstimate(
        mae_baseline_usd=mae_baseline_usd,
        mae_model_usd=mae_model_usd,
        z_service=z_service,
        carrying_rate_yr=carrying_rate_yr,
        sigma_baseline_usd=sigma_baseline,
        sigma_model_usd=sigma_model,
        safety_stock_reduction_usd=reduction,
        annual_saving_usd=reduction * carrying_rate_yr,
    )
