from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

from seeddemand.evaluation.metrics import mae, mase, rmse, seasonal_naive_scale, smape
from seeddemand.models.base import Forecaster


@dataclass(frozen=True)
class BacktestConfig:

    initial_train: int = 60
    step: int = 3
    horizon: int = 6
    seasonal_period: int = 12


DEFAULT_CONFIG = BacktestConfig()


def rolling_origin_backtest(
    y: pd.Series,
    models: tuple[Forecaster, ...],
    config: BacktestConfig = DEFAULT_CONFIG,
) -> pd.DataFrame:
    if len(y) < config.initial_train + config.horizon:
        raise ValueError("série curta demais para o protocolo configurado")

    rows: list[dict] = []
    origins = range(config.initial_train, len(y) - config.horizon + 1, config.step)
    for cut in origins:
        y_train = y.iloc[:cut]
        y_test = y.iloc[cut : cut + config.horizon]
        scale = seasonal_naive_scale(y_train, config.seasonal_period)
        for model in models:
            predictions = model.fit(y_train).predict(config.horizon)
            for step_ahead, (date, y_pred) in enumerate(predictions.items(), start=1):
                rows.append(
                    {
                        "model": model.name,
                        "origin": y_train.index[-1],
                        "date": date,
                        "horizon": step_ahead,
                        "y_true": float(y_test.loc[date]),
                        "y_pred": float(y_pred),
                        "scale": scale,
                    }
                )
    return pd.DataFrame(rows)


def summarize_backtest(results: pd.DataFrame) -> pd.DataFrame:
    summaries = []
    for model, block in results.groupby("model"):
        y_true, y_pred = block["y_true"], block["y_pred"]
        scaled_errors = (y_true - y_pred).abs() / block["scale"]
        summaries.append(
            {
                "model": model,
                "n_forecasts": len(block),
                "MAE": mae(y_true, y_pred),
                "RMSE": rmse(y_true, y_pred),
                "sMAPE_%": smape(y_true, y_pred),
                "MASE": float(scaled_errors.mean()),
            }
        )
    return pd.DataFrame(summaries).set_index("model").sort_values("MASE")


def per_horizon_mase(results: pd.DataFrame) -> pd.DataFrame:
    scaled = results.assign(ase=(results["y_true"] - results["y_pred"]).abs() / results["scale"])
    return scaled.pivot_table(index="horizon", columns="model", values="ase", aggfunc="mean")


__all__ = [
    "BacktestConfig",
    "mase",
    "per_horizon_mase",
    "rolling_origin_backtest",
    "summarize_backtest",
]
