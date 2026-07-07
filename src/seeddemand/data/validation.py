from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

import pandas as pd

Dtype = Literal["int", "float", "str", "bool"]

_DTYPE_CHECKS = {
    "int": pd.api.types.is_integer_dtype,
    "float": pd.api.types.is_numeric_dtype,
    "str": lambda s: pd.api.types.is_object_dtype(s) or pd.api.types.is_string_dtype(s),
    "bool": pd.api.types.is_bool_dtype,
}


class SchemaError(ValueError):
    pass


@dataclass(frozen=True)
class ColumnSpec:

    name: str
    dtype: Dtype
    nullable: bool = False
    min_value: float | None = None
    max_value: float | None = None
    allowed: frozenset | None = None


def _check_column(series: pd.Series, spec: ColumnSpec) -> list[str]:
    problems: list[str] = []

    if not _DTYPE_CHECKS[spec.dtype](series):
        problems.append(f"coluna '{spec.name}': dtype {series.dtype} incompatível com {spec.dtype}")
        return problems

    nulls = int(series.isna().sum())
    if nulls and not spec.nullable:
        problems.append(f"coluna '{spec.name}': {nulls} nulos em coluna não-anulável")

    values = series.dropna()
    if spec.min_value is not None and (values < spec.min_value).any():
        problems.append(
            f"coluna '{spec.name}': valores abaixo do mínimo {spec.min_value} "
            f"(menor = {values.min()})"
        )
    if spec.max_value is not None and (values > spec.max_value).any():
        problems.append(
            f"coluna '{spec.name}': valores acima do máximo {spec.max_value} "
            f"(maior = {values.max()})"
        )
    if spec.allowed is not None:
        unexpected = set(values.unique()) - set(spec.allowed)
        if unexpected:
            problems.append(f"coluna '{spec.name}': valores fora do domínio: {sorted(unexpected)}")
    return problems


def validate_frame(df: pd.DataFrame, specs: tuple[ColumnSpec, ...], source: str) -> pd.DataFrame:
    problems: list[str] = []

    missing = [spec.name for spec in specs if spec.name not in df.columns]
    problems.extend(f"coluna obrigatória ausente: '{name}'" for name in missing)

    if df.empty:
        problems.append("DataFrame vazio")

    present = [spec for spec in specs if spec.name in df.columns]
    for spec in present:
        problems.extend(_check_column(df[spec.name], spec))

    if problems:
        details = "\n  - ".join(problems)
        raise SchemaError(f"[{source}] {len(problems)} violação(ões) de schema:\n  - {details}")
    return df
