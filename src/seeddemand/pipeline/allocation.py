from __future__ import annotations
from dataclasses import dataclass
import numpy as np
import pandas as pd
from seeddemand.allocation import AllocationProblem, AllocationResult, Lot, Market, solve_allocation
from seeddemand.config import COL
from seeddemand.pipeline.settings import (
    PETROLINA_LONGHAUL_MARKETS,
    PETROLINA_LONGHAUL_MULTIPLIER,
    PETROLINA_MERCOSUR_MULTIPLIER,
    AllocationSettings,
)


@dataclass(frozen=True)
class AllocationArtifacts:
    demand_table: pd.DataFrame
    scenarios: pd.DataFrame
    costs: pd.DataFrame
    base: AllocationResult
    shocked: AllocationResult
    proportional_cost_usd: float
    saving_ratio: float
    notes: list[str]


def build_demand_table(
    comex: pd.DataFrame,
    market_forecast: pd.DataFrame,
    settings: AllocationSettings,
    product_code: int,
    flow: str,
) -> pd.DataFrame:
    demand_usd = market_forecast.groupby("pais")["yhat"].sum()
    recent = comex[
        (comex[COL.product_code] == product_code)
        & (comex[COL.flow] == flow)
        & (comex[COL.year] >= settings.price_since_year)
    ]
    totals = recent.groupby(COL.partner)[[COL.value_usd, COL.weight_kg]].sum()
    unit_price = (totals[COL.value_usd] / totals[COL.weight_kg]).reindex(demand_usd.index)
    invalid = unit_price[~np.isfinite(unit_price) | (unit_price <= 0)].index.tolist()
    if invalid:
        raise ValueError(
            f"preco unitario indefinido para {invalid} desde {settings.price_since_year}; impossivel converter demanda de US$ para kg"
        )
    table = pd.DataFrame(
        {
            "demanda_2025_usd": demand_usd.round(0),
            "preco_unitario_usd_kg": unit_price,
            "demanda_2025_kg": (demand_usd / unit_price).round(0),
        }
    )
    return table.sort_values("demanda_2025_usd", ascending=False)


def freight_for(origin: str, market: str, settings: AllocationSettings) -> tuple[float, bool]:
    known = market in settings.freight_usd_kg
    base = settings.freight_usd_kg.get(market, settings.default_freight_usd_kg)
    if origin == "Petrolina":
        multiplier = (
            PETROLINA_LONGHAUL_MULTIPLIER
            if market in PETROLINA_LONGHAUL_MARKETS
            else PETROLINA_MERCOSUR_MULTIPLIER
        )
        base *= multiplier
    return (round(base, 2), not known)


def build_problem(
    demand_table: pd.DataFrame, settings: AllocationSettings
) -> tuple[AllocationProblem, list[str]]:
    demand_kg = demand_table["demanda_2025_kg"]
    unit_price = demand_table["preco_unitario_usd_kg"]
    total_supply = float(demand_kg.sum() * settings.supply_ratio)
    leftover_cost = float(settings.leftover_cost_ratio * unit_price.mean())
    lots = tuple(
        (
            Lot(
                lot_id=f"{code}-{window}",
                origin=origin,
                supply_kg=round(total_supply * origin_share * window_share),
                leftover_cost_usd_kg=leftover_cost,
            )
            for origin, code, origin_share in settings.origin_shares
            for window, window_share in settings.window_shares
        )
    )
    markets = tuple(
        (
            Market(
                name=str(name),
                demand_kg=float(demand_kg[name]),
                shortage_cost_usd_kg=float(unit_price[name]),
            )
            for name in demand_kg.index
        )
    )
    freight, defaulted = ({}, set())
    for lot in lots:
        for market in markets:
            cost, used_default = freight_for(lot.origin, market.name, settings)
            freight[lot.lot_id, market.name] = cost
            if used_default:
                defaulted.add(market.name)
    notes = []
    if defaulted:
        notes.append(
            f"frete padrao de US$ {settings.default_freight_usd_kg:.2f}/kg aplicado a {sorted(defaulted)}, ausentes da tabela de frete"
        )
    return (AllocationProblem(lots, markets, freight).validate(), notes)


def proportional_rule_cost(problem: AllocationProblem) -> float:
    total_demand = sum((market.demand_kg for market in problem.markets))
    if total_demand <= 0:
        raise ValueError("demanda total nula: regra proporcional indefinida")
    shares = {market.name: market.demand_kg / total_demand for market in problem.markets}
    received = dict.fromkeys(shares, 0.0)
    transport = 0.0
    for lot in problem.lots:
        for market in problem.markets:
            kg = lot.supply_kg * shares[market.name]
            transport += kg * problem.transport_cost_usd_kg[lot.lot_id, market.name]
            received[market.name] += kg
    shortage = sum(
        (
            max(0.0, market.demand_kg - received[market.name]) * market.shortage_cost_usd_kg
            for market in problem.markets
        )
    )
    return transport + shortage


def run_allocation(
    comex: pd.DataFrame,
    market_forecast: pd.DataFrame,
    settings: AllocationSettings,
    product_code: int,
    flow: str,
) -> AllocationArtifacts:
    demand_table = build_demand_table(comex, market_forecast, settings, product_code, flow)
    problem, notes = build_problem(demand_table, settings)
    base = solve_allocation(problem)
    shocked = solve_allocation(
        problem.with_supply_shock(settings.shock_origin, settings.shock_reduction)
    )
    proportional = proportional_rule_cost(problem)
    shock_label = f"seca_{settings.shock_origin.lower()}_-{int(settings.shock_reduction * 100)}"
    scenarios = pd.concat(
        [base.shipments.assign(cenario="base"), shocked.shipments.assign(cenario=shock_label)],
        ignore_index=True,
    )
    costs = pd.DataFrame(
        {
            "cenario": ["proporcional", "otimo_base", "otimo_seca"],
            "custo_total_usd": [proportional, base.total_cost_usd, shocked.total_cost_usd],
        }
    )
    return AllocationArtifacts(
        demand_table=demand_table,
        scenarios=scenarios,
        costs=costs,
        base=base,
        shocked=shocked,
        proportional_cost_usd=proportional,
        saving_ratio=1 - base.total_cost_usd / proportional,
        notes=notes,
    )
