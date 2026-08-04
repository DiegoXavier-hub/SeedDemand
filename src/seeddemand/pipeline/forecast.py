from __future__ import annotations
import warnings
from dataclasses import dataclass
import numpy as np
import pandas as pd
from statsmodels.tsa.statespace.sarimax import SARIMAX
from seeddemand.config import COL
from seeddemand.evaluation import (
    BacktestConfig,
    dm_matrix,
    rolling_origin_backtest,
    summarize_backtest,
)
from seeddemand.features import monthly_series
from seeddemand.models import LSTMForecaster, ProphetForecaster, SarimaForecaster, SeasonalNaive
from seeddemand.pipeline.settings import ForecastSettings

SarimaOrder = tuple[tuple[int, int, int], tuple[int, int, int, int]]
_INTERVAL_CAPABLE = ("SARIMA", "Prophet")


@dataclass(frozen=True)
class ForecastArtifacts:
    backtest: pd.DataFrame
    metrics: pd.DataFrame
    dm_pvalues: pd.DataFrame
    total_forecast: pd.DataFrame
    market_forecast: pd.DataFrame
    market_metrics: pd.DataFrame
    champion: str
    interval_model: str
    sarima_order: SarimaOrder
    n_origins: int
    notes: list[str]


def select_sarima_order(y: pd.Series, settings: ForecastSettings) -> SarimaOrder:
    train_head = y.iloc[: settings.initial_train]
    scored: list[tuple[float, SarimaOrder]] = []
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        for order, seasonal in settings.sarima_grid:
            try:
                fitted = SARIMAX(
                    train_head,
                    order=order,
                    seasonal_order=seasonal,
                    enforce_stationarity=False,
                    enforce_invertibility=False,
                ).fit(disp=False)
            except Exception:
                continue
            if np.isfinite(fitted.aic):
                scored.append((float(fitted.aic), (order, seasonal)))
    if not scored:
        raise RuntimeError(
            "nenhum candidato SARIMA convergiu na janela inicial; verifique a serie-alvo ou ajuste sarima_grid"
        )
    scored.sort(key=lambda item: item[0])
    return scored[0][1]


def build_models(settings: ForecastSettings, order: SarimaOrder) -> tuple:
    sarima_order, seasonal_order = order
    return (
        SeasonalNaive(period=settings.seasonal_period),
        SarimaForecaster(sarima_order, seasonal_order, name="SARIMA"),
        ProphetForecaster(),
        LSTMForecaster(
            window=settings.lstm_window, epochs=settings.lstm_epochs, seed=settings.seed
        ),
    )


def _interval_generator(champion: str, order: SarimaOrder, y: pd.Series) -> tuple[object, str]:
    sarima_order, seasonal_order = order
    factories = {
        "SARIMA": lambda: SarimaForecaster(sarima_order, seasonal_order, name="SARIMA"),
        "Prophet": ProphetForecaster,
    }
    chosen = champion if champion in factories else _INTERVAL_CAPABLE[0]
    return (factories[chosen]().fit(y), chosen)


def forecast_markets(
    comex: pd.DataFrame, settings: ForecastSettings, order: SarimaOrder
) -> tuple[pd.DataFrame, pd.DataFrame, list[str]]:
    sarima_order, seasonal_order = order
    exports = comex[
        (comex[COL.product_code] == settings.product_code) & (comex[COL.flow] == settings.flow)
    ]
    leaders = exports.groupby(COL.partner)[COL.value_usd].sum().nlargest(settings.top_markets)
    protocol = BacktestConfig(
        initial_train=settings.initial_train,
        step=settings.market_step,
        horizon=settings.horizon,
        seasonal_period=settings.seasonal_period,
    )
    rows, projections, notes = ([], [], [])
    for market in leaders.index:
        y_market = monthly_series(
            comex, settings.product_code, flow=settings.flow, partner=str(market)
        )
        try:
            results = rolling_origin_backtest(
                y_market,
                (
                    SeasonalNaive(period=settings.seasonal_period),
                    SarimaForecaster(sarima_order, seasonal_order, name="SARIMA"),
                ),
                protocol,
            )
        except ValueError as exc:
            notes.append(f"mercado '{market}' excluido do backtest por serie curta ({exc})")
            continue
        summary = summarize_backtest(results)
        rows.append(
            {
                "pais": market,
                "melhor_modelo": summary.index[0],
                "MASE_naive": summary.loc["SeasonalNaive", "MASE"],
                "MASE_sarima": summary.loc["SARIMA", "MASE"],
            }
        )
        interval = (
            SarimaForecaster(sarima_order, seasonal_order, name="SARIMA")
            .fit(y_market)
            .predict_interval(settings.forecast_horizon)
            .assign(pais=market, modelo_vencedor=summary.index[0])
            .reset_index(names="date")
        )
        projections.append(interval)
    if not projections:
        raise RuntimeError(
            "nenhum mercado sobreviveu ao protocolo de backtest; a etapa de alocacao ficaria sem demanda"
        )
    market_metrics = pd.DataFrame(rows).set_index("pais")
    market_forecast = pd.concat(projections, ignore_index=True)
    return (market_forecast, market_metrics, notes)


def run_forecast(comex: pd.DataFrame, settings: ForecastSettings) -> ForecastArtifacts:
    y = monthly_series(comex, settings.product_code, flow=settings.flow)
    order = select_sarima_order(y, settings)
    protocol = BacktestConfig(
        initial_train=settings.initial_train,
        step=settings.step,
        horizon=settings.horizon,
        seasonal_period=settings.seasonal_period,
    )
    backtest = rolling_origin_backtest(y, build_models(settings, order), protocol)
    metrics = summarize_backtest(backtest)
    dm_pvalues = dm_matrix(backtest, horizon=settings.horizon)
    champion = str(metrics.index[0])
    generator, interval_model = _interval_generator(champion, order, y)
    total_forecast = generator.predict_interval(settings.forecast_horizon)
    notes: list[str] = []
    if interval_model != champion:
        notes.append(
            f"campeao do backtest ({champion}) nao produz intervalo nativo; intervalo publicado gerado por {interval_model}"
        )
    market_forecast, market_metrics, market_notes = forecast_markets(comex, settings, order)
    notes.extend(market_notes)
    return ForecastArtifacts(
        backtest=backtest,
        metrics=metrics,
        dm_pvalues=dm_pvalues,
        total_forecast=total_forecast,
        market_forecast=market_forecast,
        market_metrics=market_metrics,
        champion=champion,
        interval_model=interval_model,
        sarima_order=order,
        n_origins=int(backtest["origin"].nunique()),
        notes=notes,
    )
