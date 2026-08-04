from __future__ import annotations
from dataclasses import dataclass
import pandas as pd
from seeddemand.config import COL
from seeddemand.features import monthly_series
from seeddemand.features.climate import monthly_climate
from seeddemand.monitoring import (
    ValueEstimate,
    accuracy_to_value,
    bias_by_segment,
    drift_report,
    retraining_trigger,
)
from seeddemand.pipeline.settings import MonitoringSettings

TARGET_COLUMN = "exportacao_usd"


@dataclass(frozen=True)
class MonitoringArtifacts:
    drift: pd.DataFrame
    bias_by_horizon: pd.DataFrame
    bias_by_month: pd.DataFrame
    rolling_mase: pd.Series
    retraining_triggered: bool
    value: ValueEstimate
    monitored_model: str
    notes: list[str]


def build_monitoring_panel(
    comex: pd.DataFrame,
    climate_daily: pd.DataFrame,
    settings: MonitoringSettings,
    product_code: int,
    flow: str,
) -> pd.DataFrame:
    target = monthly_series(comex, product_code, flow=flow).rename(TARGET_COLUMN)
    hub = (
        monthly_climate(climate_daily)
        .query(f"{COL.location} == @settings.climate_hub")
        .set_index(COL.date)
    )
    if hub.empty:
        raise ValueError(
            f"polo climatico '{settings.climate_hub}' ausente da base NASA POWER; painel de drift nao pode ser montado"
        )
    return pd.concat([target, hub[list(settings.climate_columns)]], axis=1)


def split_reference_production(
    panel: pd.DataFrame, settings: MonitoringSettings
) -> tuple[pd.DataFrame, pd.DataFrame]:
    reference = panel.loc[: settings.reference_end]
    production = panel.loc[settings.reference_end :].iloc[1:]
    if reference.empty or production.empty:
        raise ValueError(
            f"corte de drift em {settings.reference_end} deixou uma janela vazia (referencia={len(reference)}, producao={len(production)})"
        )
    return (reference, production)


def target_drift_status(drift: pd.DataFrame) -> dict[str, object]:
    row = drift.loc[drift["coluna"] == TARGET_COLUMN]
    if row.empty:
        return {"coluna": TARGET_COLUMN, "status": "indisponivel", "psi": None, "ks_pvalue": None}
    record = row.iloc[0]
    return {
        "coluna": TARGET_COLUMN,
        "status": str(record["status"]),
        "psi": float(record["psi"]),
        "ks_pvalue": float(record["ks_pvalue"]),
    }


def run_monitoring(
    comex: pd.DataFrame,
    climate_daily: pd.DataFrame,
    backtest: pd.DataFrame,
    metrics: pd.DataFrame,
    champion: str,
    settings: MonitoringSettings,
    product_code: int,
    flow: str,
    baseline: str = "SeasonalNaive",
) -> MonitoringArtifacts:
    panel = build_monitoring_panel(comex, climate_daily, settings, product_code, flow)
    reference, production = split_reference_production(panel, settings)
    drift = drift_report(reference, production)
    notes: list[str] = []
    monitored = champion if champion in set(backtest["model"]) else baseline
    if monitored != champion:
        notes.append(f"campeao '{champion}' ausente do backtest; monitorando '{monitored}'")
    block = backtest[backtest["model"] == monitored].copy()
    block["mes"] = pd.to_datetime(block["date"]).dt.month
    bias_horizon = bias_by_segment(block, "horizon")
    bias_month = bias_by_segment(block, "mes")
    block["ase"] = (block["y_true"] - block["y_pred"]).abs() / block["scale"]
    rolling = (
        block.groupby("origin")["ase"].mean().rolling(settings.rolling_origins).mean().dropna()
    )
    triggered = retraining_trigger(
        rolling, threshold=settings.retrain_threshold, consecutive=settings.retrain_consecutive
    )
    missing = [name for name in (baseline, monitored) if name not in metrics.index]
    if missing:
        raise ValueError(f"metricas ausentes para {missing}; valor monetario nao pode ser estimado")
    value = accuracy_to_value(
        mae_baseline_usd=float(metrics.loc[baseline, "MAE"]),
        mae_model_usd=float(metrics.loc[monitored, "MAE"]),
        z_service=settings.z_service,
        carrying_rate_yr=settings.carrying_rate_yr,
    )
    return MonitoringArtifacts(
        drift=drift,
        bias_by_horizon=bias_horizon,
        bias_by_month=bias_month,
        rolling_mase=rolling,
        retraining_triggered=triggered,
        value=value,
        monitored_model=monitored,
        notes=notes,
    )
