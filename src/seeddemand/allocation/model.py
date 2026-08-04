from __future__ import annotations
from dataclasses import dataclass, field
import pandas as pd
import pulp

_OPTIMAL = "Optimal"
_SHIPMENT_COLUMNS = ("lot_id", "origin", "market", "kg", "cost_usd")
_SHORTAGE_COLUMNS = ("market", "kg", "cost_usd")
_LEFTOVER_COLUMNS = ("lot_id", "kg", "cost_usd")
_KG_TOLERANCE = 1e-09


class AllocationError(ValueError):
    pass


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

    def validate(self) -> AllocationProblem:
        problems: list[str] = []
        if not self.lots:
            problems.append("nenhum lote informado")
        if not self.markets:
            problems.append("nenhum mercado informado")
        lot_ids = [lot.lot_id for lot in self.lots]
        market_names = [market.name for market in self.markets]
        for label, names in (("lote", lot_ids), ("mercado", market_names)):
            duplicates = sorted({name for name in names if names.count(name) > 1})
            if duplicates:
                problems.append(f"{label}(s) com id duplicado: {duplicates}")
        problems.extend(
            (
                f"lote '{lot.lot_id}': oferta negativa ({lot.supply_kg})"
                for lot in self.lots
                if lot.supply_kg < 0
            )
        )
        problems.extend(
            (
                f"lote '{lot.lot_id}': custo de sobra negativo ({lot.leftover_cost_usd_kg})"
                for lot in self.lots
                if lot.leftover_cost_usd_kg < 0
            )
        )
        problems.extend(
            (
                f"mercado '{market.name}': demanda negativa ({market.demand_kg})"
                for market in self.markets
                if market.demand_kg < 0
            )
        )
        problems.extend(
            (
                f"mercado '{market.name}': custo de falta negativo ({market.shortage_cost_usd_kg})"
                for market in self.markets
                if market.shortage_cost_usd_kg < 0
            )
        )
        known_lots, known_markets = (set(lot_ids), set(market_names))
        for (lot_id, market_name), cost in sorted(self.transport_cost_usd_kg.items()):
            if lot_id not in known_lots:
                problems.append(f"rota ('{lot_id}', '{market_name}'): lote inexistente")
            if market_name not in known_markets:
                problems.append(f"rota ('{lot_id}', '{market_name}'): mercado inexistente")
            if cost < 0:
                problems.append(f"rota ('{lot_id}', '{market_name}'): frete negativo ({cost})")
        if problems:
            details = "\n  - ".join(problems)
            raise AllocationError(
                f"instância de alocação inválida ({len(problems)} problema(s)):\n  - {details}"
            )
        return self

    def with_supply_shock(self, origin: str, reduction_pct: float) -> AllocationProblem:
        if not 0 <= reduction_pct <= 1:
            raise ValueError("reduction_pct deve estar em [0, 1]")
        known_origins = {lot.origin for lot in self.lots}
        if origin not in known_origins:
            raise AllocationError(
                f"origem '{origin}' não existe entre os lotes; disponíveis: {sorted(known_origins)}"
            )
        shocked = tuple(
            (
                Lot(
                    lot.lot_id,
                    lot.origin,
                    lot.supply_kg * (1 - reduction_pct) if lot.origin == origin else lot.supply_kg,
                    lot.leftover_cost_usd_kg,
                )
                for lot in self.lots
            )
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


def _tidy(rows: list[dict], columns: tuple[str, ...]) -> pd.DataFrame:
    return pd.DataFrame(rows, columns=list(columns))


def solve_allocation(problem: AllocationProblem) -> AllocationResult:
    problem.validate()
    lp = pulp.LpProblem("seed_lot_allocation", pulp.LpMinimize)
    pairs = list(problem.transport_cost_usd_kg)
    x = pulp.LpVariable.dicts("ship", pairs, lowBound=0)
    short = pulp.LpVariable.dicts("short", [m.name for m in problem.markets], lowBound=0)
    left = pulp.LpVariable.dicts("left", [lot.lot_id for lot in problem.lots], lowBound=0)
    lp += (
        pulp.lpSum((problem.transport_cost_usd_kg[p] * x[p] for p in pairs))
        + pulp.lpSum((m.shortage_cost_usd_kg * short[m.name] for m in problem.markets))
        + pulp.lpSum((lot.leftover_cost_usd_kg * left[lot.lot_id] for lot in problem.lots))
    )
    for lot in problem.lots:
        outgoing = [x[p] for p in pairs if p[0] == lot.lot_id]
        lp += (pulp.lpSum(outgoing) + left[lot.lot_id] == lot.supply_kg, f"lote_{lot.lot_id}")
    for market in problem.markets:
        incoming = [x[p] for p in pairs if p[1] == market.name]
        lp += (pulp.lpSum(incoming) + short[market.name] == market.demand_kg, f"mkt_{market.name}")
    lp.solve(pulp.PULP_CBC_CMD(msg=False))
    status = pulp.LpStatus[lp.status]
    if status != _OPTIMAL:
        raise AllocationError(
            f"LP encerrou como '{status}', não '{_OPTIMAL}' — nenhum custo é confiável. ({len(problem.lots)} lotes, {len(problem.markets)} mercados, {len(pairs)} rotas)"
        )
    origin_of = {lot.lot_id: lot.origin for lot in problem.lots}
    shipments = _tidy(
        [
            {
                "lot_id": lot_id,
                "origin": origin_of[lot_id],
                "market": market,
                "kg": x[lot_id, market].value() or 0.0,
                "cost_usd": (x[lot_id, market].value() or 0.0)
                * problem.transport_cost_usd_kg[lot_id, market],
            }
            for lot_id, market in pairs
        ],
        _SHIPMENT_COLUMNS,
    )
    shipments = shipments[shipments["kg"] > _KG_TOLERANCE].reset_index(drop=True)
    shortages = _tidy(
        [
            {
                "market": m.name,
                "kg": short[m.name].value() or 0.0,
                "cost_usd": (short[m.name].value() or 0.0) * m.shortage_cost_usd_kg,
            }
            for m in problem.markets
        ],
        _SHORTAGE_COLUMNS,
    )
    leftovers = _tidy(
        [
            {
                "lot_id": lot.lot_id,
                "kg": left[lot.lot_id].value() or 0.0,
                "cost_usd": (left[lot.lot_id].value() or 0.0) * lot.leftover_cost_usd_kg,
            }
            for lot in problem.lots
        ],
        _LEFTOVER_COLUMNS,
    )
    transport_cost = float(shipments["cost_usd"].sum())
    shortage_cost = float(shortages["cost_usd"].sum())
    leftover_cost = float(leftovers["cost_usd"].sum())
    return AllocationResult(
        status=status,
        shipments=shipments,
        shortages=shortages[shortages["kg"] > _KG_TOLERANCE].reset_index(drop=True),
        leftovers=leftovers[leftovers["kg"] > _KG_TOLERANCE].reset_index(drop=True),
        total_cost_usd=transport_cost + shortage_cost + leftover_cost,
        transport_cost_usd=transport_cost,
        shortage_cost_usd=shortage_cost,
        leftover_cost_usd=leftover_cost,
    )
