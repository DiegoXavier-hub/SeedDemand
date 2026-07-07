from __future__ import annotations

from pathlib import Path

import duckdb
import pandas as pd

from seeddemand.config import DATA_DIR, SQL_DIR
from seeddemand.data.loaders import load_comexstat, load_comtrade, load_nasa_power

STAR_SCHEMA_FILE = "00_create_star_schema.sql"


def _read_sql(name: str, sql_dir: Path) -> str:
    path = sql_dir / name
    if not path.exists():
        available = sorted(p.name for p in sql_dir.glob("*.sql"))
        raise FileNotFoundError(
            f"SQL '{name}' não encontrado em {sql_dir}. Disponíveis: {available}"
        )
    return path.read_text(encoding="utf-8")


def build_warehouse(
    data_dir: Path = DATA_DIR, sql_dir: Path = SQL_DIR
) -> duckdb.DuckDBPyConnection:
    con = duckdb.connect(":memory:")
    con.register("v_comercio_mensal", load_comexstat(data_dir))
    con.register("v_comercio_anual", load_comtrade(data_dir))
    con.register("v_clima_diario", load_nasa_power(data_dir))
    con.execute(_read_sql(STAR_SCHEMA_FILE, sql_dir))
    return con


def run_sql_file(
    con: duckdb.DuckDBPyConnection, name: str, sql_dir: Path = SQL_DIR
) -> pd.DataFrame:
    return con.execute(_read_sql(name, sql_dir)).df()
