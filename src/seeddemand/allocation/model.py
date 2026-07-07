from __future__ import annotations

from dataclasses import dataclass, field

import pandas as pd
import pulp


@dataclass(frozen=True)
class Lot:

    lot_id: str
    origin: str
    supply_kg: float
    leftover_cost_usd_kg: float


@dataclass(frozen=True)
class Market:

    name: str
    demand_kg: float
    shortage_cost_usd_kg: float


@dataclass(frozen=True)
class AllocationProblem:

    lots: tuple[Lot, ...]
    markets: tuple[Market, ...]
    transport_cost_usd_kg: dict[tuple[str, str], float] = field(default_factory=dict)

    def with_supply_shock(self, origin: str, reduction_pct: float) -> AllocationProblem:
        if not 0 <= reduction_pct <= 1:
            raise ValueError("reduction_pct deve estar em [0, 1]")
        shocked = tuple(
            Lot(
                lot.lot_id,
                lot.origin,
                lot.supply_kg * (1 - reduction_pct) if lot.origin == origin else lot.supply_kg,
                lot.leftover_cost_usd_kg,
            )
            for lot in self.lots
        )
        return AllocationProblem(shocked, self.markets, dict(self.transport_cost_usd_kg))


@dataclass(frozen=True)
class AllocationResult:

    status: str
    shipments: pd.DataFrame
    shortages: pd.DataFrame
    leftovers: pd.DataFrame
    total_cost_usd: float
    transport_cost_usd: float
    shortage_cost_usd: float
    leftover_cost_usd: float


def solve_allocation(problem: AllocationProblem) -> AllocationResult:
    if not problem.lots or not problem.markets:
        raise ValueError("problema precisa de ao menos 1 lote e 1 mercado")

    lp = pulp.LpProblem("seed_lot_allocation", pulp.LpMinimize)
    pairs = list(problem.transport_cost_usd_kg)

    x = pulp.LpVariable.dicts("ship", pairs, lowBound=0)
    short = pulp.LpVariable.dicts("short", [m.name for m in problem.markets], lowBound=0)
    left = pulp.LpVariable.dicts("left", [lot.lot_id for lot in problem.lots], lowBound=0)

    lp += (
        pulp.lpSum(problem.transport_cost_usd_kg[p] * x[p] for p in pairs)
        + pulp.lpSum(m.shortage_cost_usd_kg * short[m.name] for m in problem.markets)
        + pulp.lpSum(lot.leftover_cost_usd_kg * left[lot.lot_id] for lot in problem.lots)
    )

    for lot in problem.lots:
        outgoing = [x[p] for p in pairs if p[0] == lot.lot_id]
        lp += pulp.lpSum(outgoing) + left[lot.lot_id] == lot.supply_kg, f"lote_{lot.lot_id}"
    for market in problem.markets:
        incoming = [x[p] for p in pairs if p[1] == market.name]
        lp += pulp.lpSum(incoming) + short[market.name] == market.demand_kg, f"mkt_{market.name}"

    lp.solve(pulp.PULP_CBC_CMD(msg=False))
    status = pulp.LpStatus[lp.status]

    origin_of = {lot.lot_id: lot.origin for lot in problem.lots}
    shipments = pd.DataFrame(
        [
            {
                "lot_id": lot_id,
                "origin": origin_of[lot_id],
                "market": market,
                "kg": x[(lot_id, market)].value() or 0.0,
                "cost_usd": (x[(lot_id, market)].value() or 0.0)
                * problem.transport_cost_usd_kg[(lot_id, market)],
            }
            for (lot_id, market) in pairs
        ]
    )
    shipments = shipments[shipments["kg"] > 1e-9].reset_index(drop=True)

    shortages = pd.DataFrame(
        [
            {
                "market": m.name,
                "kg": short[m.name].value() or 0.0,
                "cost_usd": (short[m.name].value() or 0.0) * m.shortage_cost_usd_kg,
            }
            for m in problem.markets
        ]
    )
    leftovers = pd.DataFrame(
        [
            {
                "lot_id": lot.lot_id,
                "kg": left[lot.lot_id].value() or 0.0,
                "cost_usd": (left[lot.lot_id].value() or 0.0) * lot.leftover_cost_usd_kg,
            }
            for lot in problem.lots
        ]
    )

    transport_cost = float(shipments["cost_usd"].sum())
    shortage_cost = float(shortages["cost_usd"].sum())
    leftover_cost = float(leftovers["cost_usd"].sum())
    return AllocationResult(
        status=status,
        shipments=shipments,
        shortages=shortages[shortages["kg"] > 1e-9].reset_index(drop=True),
        leftovers=leftovers[leftovers["kg"] > 1e-9].reset_index(drop=True),
        total_cost_usd=transport_cost + shortage_cost + leftover_cost,
        transport_cost_usd=transport_cost,
        shortage_cost_usd=shortage_cost,
        leftover_cost_usd=leftover_cost,
    )
