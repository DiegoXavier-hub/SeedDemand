from __future__ import annotations
import time
from dataclasses import dataclass
from pathlib import Path
import pandas as pd
from seeddemand.config import DATA_DIR, OUTPUTS_DIR, RAW_FILES
from seeddemand.data import load_comexstat, load_nasa_power
from seeddemand.pipeline.allocation import AllocationArtifacts, run_allocation
from seeddemand.pipeline.forecast import ForecastArtifacts, run_forecast
from seeddemand.pipeline.manifest import InputFingerprint, RunManifest
from seeddemand.pipeline.monitoring import MonitoringArtifacts, run_monitoring, target_drift_status
from seeddemand.pipeline.settings import DEFAULT_SETTINGS, PipelineSettings

MANIFEST_FILE = "run_manifest.json"


@dataclass(frozen=True)
class PipelineResult:
    forecast: ForecastArtifacts
    allocation: AllocationArtifacts
    monitoring: MonitoringArtifacts
    manifest: RunManifest
    outputs_dir: Path
    written: list[str]


def _fingerprint_inputs(
    manifest: RunManifest, data_dir: Path, comex: pd.DataFrame, climate: pd.DataFrame
) -> None:
    from seeddemand.config import COL

    period = f"{comex[COL.date].min():%Y-%m} a {comex[COL.date].max():%Y-%m}"
    manifest.add_input(
        InputFingerprint.of(data_dir / RAW_FILES.comexstat, rows=len(comex), period=period)
    )
    climate_period = f"{climate[COL.date].min():%Y-%m-%d} a {climate[COL.date].max():%Y-%m-%d}"
    manifest.add_input(
        InputFingerprint.of(
            data_dir / RAW_FILES.nasa_power, rows=len(climate), period=climate_period
        )
    )


def _write(frame: pd.DataFrame, path: Path, **kwargs) -> str:
    frame.to_csv(path, **kwargs)
    return path.name


def run_pipeline(
    settings: PipelineSettings = DEFAULT_SETTINGS,
    data_dir: Path = DATA_DIR,
    outputs_dir: Path = OUTPUTS_DIR,
) -> PipelineResult:
    outputs_dir.mkdir(parents=True, exist_ok=True)
    manifest = RunManifest(settings=settings.to_dict())
    comex = load_comexstat(data_dir)
    climate = load_nasa_power(data_dir)
    _fingerprint_inputs(manifest, data_dir, comex, climate)
    product_code = settings.forecast.product_code
    flow = settings.forecast.flow
    written: list[str] = []
    started = time.perf_counter()
    forecast = run_forecast(comex, settings.forecast)
    step_outputs = [
        _write(forecast.total_forecast, outputs_dir / "previsao_total_12m.csv", index_label="date"),
        _write(forecast.backtest, outputs_dir / "backtest_total.csv", index=False),
        _write(forecast.metrics, outputs_dir / "backtest_metricas.csv"),
        _write(forecast.market_forecast, outputs_dir / "previsao_mercados_12m.csv", index=False),
        _write(forecast.market_metrics, outputs_dir / "backtest_mercados.csv"),
        _write(forecast.dm_pvalues, outputs_dir / "backtest_dm_pvalores.csv"),
    ]
    manifest.add_step("previsao", time.perf_counter() - started, step_outputs)
    written.extend(step_outputs)
    started = time.perf_counter()
    allocation = run_allocation(
        comex, forecast.market_forecast, settings.allocation, product_code, flow
    )
    step_outputs = [
        _write(allocation.scenarios, outputs_dir / "alocacao_cenarios.csv", index=False),
        _write(allocation.costs, outputs_dir / "alocacao_custos.csv", index=False),
        _write(allocation.demand_table, outputs_dir / "demanda_prevista_kg.csv"),
    ]
    manifest.add_step("alocacao", time.perf_counter() - started, step_outputs)
    written.extend(step_outputs)
    started = time.perf_counter()
    monitoring = run_monitoring(
        comex,
        climate,
        forecast.backtest,
        forecast.metrics,
        forecast.champion,
        settings.monitoring,
        product_code,
        flow,
    )
    step_outputs = [
        _write(monitoring.drift, outputs_dir / "monitoramento_drift.csv", index=False),
        _write(monitoring.bias_by_horizon, outputs_dir / "monitoramento_vies_horizonte.csv"),
        _write(
            monitoring.rolling_mase.to_frame("mase_movel"),
            outputs_dir / "monitoramento_mase_movel.csv",
            index_label="origin",
        ),
    ]
    manifest.add_step("monitoramento", time.perf_counter() - started, step_outputs)
    written.extend(step_outputs)
    for note in (*forecast.notes, *allocation.notes, *monitoring.notes):
        manifest.warn(note)
    drift_status = target_drift_status(monitoring.drift)
    manifest.metrics = {
        "previsao": {
            "campeao": forecast.champion,
            "modelo_do_intervalo": forecast.interval_model,
            "sarima_order": [list(forecast.sarima_order[0]), list(forecast.sarima_order[1])],
            "origens": forecast.n_origins,
            "MASE": {str(k): round(float(v), 4) for k, v in forecast.metrics["MASE"].items()},
            "MAE": {str(k): round(float(v), 2) for k, v in forecast.metrics["MAE"].items()},
            "total_12m_usd": round(float(forecast.total_forecast["yhat"].sum()), 2),
        },
        "alocacao": {
            "status_base": allocation.base.status,
            "custo_proporcional_usd": round(allocation.proportional_cost_usd, 2),
            "custo_otimo_usd": round(allocation.base.total_cost_usd, 2),
            "custo_seca_usd": round(allocation.shocked.total_cost_usd, 2),
            "economia_pct": round(allocation.saving_ratio * 100, 2),
        },
        "monitoramento": {
            "modelo": monitoring.monitored_model,
            "drift_alvo": drift_status,
            "retreino_disparado": monitoring.retraining_triggered,
            "reducao_estoque_seguranca_usd": round(monitoring.value.safety_stock_reduction_usd, 2),
            "economia_anual_usd": round(monitoring.value.annual_saving_usd, 2),
        },
    }
    manifest_path = manifest.write(outputs_dir / MANIFEST_FILE)
    written.append(manifest_path.name)
    return PipelineResult(
        forecast=forecast,
        allocation=allocation,
        monitoring=monitoring,
        manifest=manifest,
        outputs_dir=outputs_dir,
        written=written,
    )
