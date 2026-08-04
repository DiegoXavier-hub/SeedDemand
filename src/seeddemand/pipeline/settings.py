from __future__ import annotations
from dataclasses import asdict, dataclass, field
from typing import Any
from seeddemand.config import NCM_VEGETABLE_SEEDS

FREIGHT_FROM_UBERLANDIA_USD_KG: dict[str, float] = {
    "Argentina": 1.2,
    "Paraguai": 0.9,
    "Chile": 1.6,
    "Colômbia": 2.2,
    "Equador": 2.4,
    "Estados Unidos": 3.8,
    "França": 4.5,
}
DEFAULT_FREIGHT_USD_KG: float = 3.0
PETROLINA_LONGHAUL_MARKETS: tuple[str, ...] = ("Estados Unidos", "França")
PETROLINA_MERCOSUR_MULTIPLIER: float = 1.15
PETROLINA_LONGHAUL_MULTIPLIER: float = 0.9


@dataclass(frozen=True)
class ForecastSettings:
    product_code: int = NCM_VEGETABLE_SEEDS
    flow: str = "export"
    initial_train: int = 60
    step: int = 3
    horizon: int = 6
    seasonal_period: int = 12
    market_step: int = 6
    top_markets: int = 6
    forecast_horizon: int = 12
    sarima_grid: tuple[tuple[tuple[int, int, int], tuple[int, int, int, int]], ...] = (
        ((1, 0, 1), (0, 1, 1, 12)),
        ((0, 1, 1), (0, 1, 1, 12)),
        ((1, 1, 1), (0, 1, 1, 12)),
        ((1, 0, 1), (1, 1, 0, 12)),
        ((2, 0, 1), (0, 1, 1, 12)),
        ((1, 0, 0), (1, 1, 1, 12)),
    )
    lstm_window: int = 24
    lstm_epochs: int = 250
    seed: int = 42


@dataclass(frozen=True)
class AllocationSettings:
    price_since_year: int = 2022
    supply_ratio: float = 0.92
    leftover_cost_ratio: float = 0.3
    origin_shares: tuple[tuple[str, str, float], ...] = (
        ("Uberlandia", "UDI", 0.55),
        ("Petrolina", "PET", 0.45),
    )
    window_shares: tuple[tuple[str, float], ...] = (("safra", 0.6), ("contra", 0.4))
    freight_usd_kg: dict[str, float] = field(
        default_factory=lambda: dict(FREIGHT_FROM_UBERLANDIA_USD_KG)
    )
    default_freight_usd_kg: float = DEFAULT_FREIGHT_USD_KG
    shock_origin: str = "Uberlandia"
    shock_reduction: float = 0.4


@dataclass(frozen=True)
class MonitoringSettings:
    reference_end: str = "2019-12-01"
    climate_hub: str = "Uberlandia_MG_BR"
    climate_columns: tuple[str, ...] = ("t2m_mean", "precip_mm", "radiation_mj_m2", "rh_pct")
    retrain_threshold: float = 1.25
    retrain_consecutive: int = 3
    rolling_origins: int = 3
    z_service: float = 1.645
    carrying_rate_yr: float = 0.25


@dataclass(frozen=True)
class PipelineSettings:
    forecast: ForecastSettings = field(default_factory=ForecastSettings)
    allocation: AllocationSettings = field(default_factory=AllocationSettings)
    monitoring: MonitoringSettings = field(default_factory=MonitoringSettings)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


DEFAULT_SETTINGS = PipelineSettings()
