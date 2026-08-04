from __future__ import annotations
import pandas as pd
from seeddemand.config import COL


def monthly_series(
    comex: pd.DataFrame,
    product_code: int,
    flow: str = "export",
    partner: str | None = None,
    target: str = COL.value_usd,
) -> pd.Series:
    mask = (comex[COL.product_code] == product_code) & (comex[COL.flow] == flow)
    if partner is not None:
        mask &= comex[COL.partner] == partner
    subset = comex.loc[mask]
    if subset.empty:
        criteria = f"product_code={product_code}, flow={flow!r}"
        if partner is not None:
            criteria += f", partner={partner!r}"
        raise ValueError(
            f"nenhuma linha casa com o filtro ({criteria}); série-alvo vazia não é resultado válido"
        )
    series = subset.groupby(COL.date)[target].sum().asfreq("MS", fill_value=0)
    series.name = target
    return series
