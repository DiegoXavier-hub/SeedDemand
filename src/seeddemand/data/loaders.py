from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from seeddemand.config import (
    COL,
    COMTRADE_REPORTERS,
    DATA_DIR,
    NASA_LOCATIONS,
    NASA_MISSING_VALUE,
    NCM_LABELS,
    RAW_FILES,
)
from seeddemand.data.validation import ColumnSpec, validate_frame

WORLD_LABEL = "Mundo"

_COMEXSTAT_SPECS: tuple[ColumnSpec, ...] = (
    ColumnSpec("coNcm", "int", min_value=12090000, max_value=12099999),
    ColumnSpec("year", "int", min_value=2000, max_value=2100),
    ColumnSpec("monthNumber", "int", min_value=1, max_value=12),
    ColumnSpec("country", "str"),
    ColumnSpec("state", "str"),
    ColumnSpec("metricFOB", "float", min_value=0),
    ColumnSpec("metricKG", "float", min_value=0),
    ColumnSpec("flow", "str", allowed=frozenset({"export", "import"})),
)

_COMTRADE_SPECS: tuple[ColumnSpec, ...] = (
    ColumnSpec("refYear", "int", min_value=2000, max_value=2100),
    ColumnSpec("reporterCode", "int", min_value=1, max_value=999),
    ColumnSpec("flowCode", "str", allowed=frozenset({"X", "M"})),
    ColumnSpec("partnerCode", "int", min_value=0, max_value=999),
    ColumnSpec("cmdCode", "int", min_value=1209, max_value=1209),
    ColumnSpec("netWgt", "float", nullable=True, min_value=0),
    ColumnSpec("primaryValue", "float", min_value=0),
    ColumnSpec("reporter_nome", "str"),
)

_NASA_SPECS: tuple[ColumnSpec, ...] = (
    ColumnSpec("data_YYYYMMDD", "int", min_value=20000101, max_value=21001231),
    ColumnSpec("T2M", "float", nullable=True),
    ColumnSpec("T2M_MAX", "float", nullable=True),
    ColumnSpec("T2M_MIN", "float", nullable=True),
    ColumnSpec("PRECTOTCORR", "float", nullable=True),
    ColumnSpec("ALLSKY_SFC_SW_DWN", "float", nullable=True),
    ColumnSpec("RH2M", "float", nullable=True),
    ColumnSpec("local", "str", allowed=frozenset(NASA_LOCATIONS)),
    ColumnSpec("latitude", "float", min_value=-90, max_value=90),
    ColumnSpec("longitude", "float", min_value=-180, max_value=180),
)


def _unit_price(value_usd: pd.Series, weight_kg: pd.Series) -> pd.Series:
    weight = weight_kg.astype(float)
    return pd.Series(
        np.where(weight > 0, value_usd.astype(float) / weight.replace(0, np.nan), np.nan),
        index=value_usd.index,
        name=COL.unit_price,
    )


def tidy_comexstat(raw: pd.DataFrame) -> pd.DataFrame:
    date = pd.to_datetime(
        {"year": raw["year"], "month": raw["monthNumber"], "day": 1}, errors="raise"
    )
    tidy = pd.DataFrame(
        {
            COL.date: date,
            COL.year: raw["year"].astype(int),
            COL.month: raw["monthNumber"].astype(int),
            COL.flow: raw["flow"],
            COL.reporter: "Brasil",
            COL.partner: raw["country"].str.strip(),
            COL.state: raw["state"].str.strip(),
            COL.product_code: raw["coNcm"].astype(int),
            COL.value_usd: raw["metricFOB"].astype(float),
            COL.weight_kg: raw["metricKG"].astype(float),
        }
    )
    tidy[COL.product_label] = tidy[COL.product_code].map(NCM_LABELS).fillna("Desconhecido")
    tidy[COL.unit_price] = _unit_price(tidy[COL.value_usd], tidy[COL.weight_kg])
    return tidy.sort_values([COL.date, COL.flow, COL.product_code]).reset_index(drop=True)


def load_comexstat(data_dir: Path = DATA_DIR) -> pd.DataFrame:
    raw = pd.read_csv(data_dir / RAW_FILES.comexstat)
    validate_frame(raw, _COMEXSTAT_SPECS, RAW_FILES.comexstat)
    return tidy_comexstat(raw)


def _partner_names(data_dir: Path) -> pd.Series:
    ref = pd.read_csv(data_dir / RAW_FILES.ref_partners)
    return ref.set_index(ref["PartnerCode"].astype(int))["PartnerDesc"]


def tidy_comtrade(raw: pd.DataFrame, partner_names: pd.Series) -> pd.DataFrame:
    partner = (
        raw["partnerCode"]
        .astype(int)
        .map(partner_names)
        .where(raw["partnerCode"].astype(int) != 0, WORLD_LABEL)
        .fillna("Desconhecido")
    )
    tidy = pd.DataFrame(
        {
            COL.date: pd.to_datetime(raw["refYear"].astype(str) + "-01-01"),
            COL.year: raw["refYear"].astype(int),
            COL.flow: raw["flowCode"].map({"X": "export", "M": "import"}),
            COL.reporter: raw["reporterCode"].astype(int).map(COMTRADE_REPORTERS),
            COL.partner: partner,
            COL.product_code: raw["cmdCode"].astype(int),
            COL.value_usd: raw["primaryValue"].astype(float),
            COL.weight_kg: raw["netWgt"].astype(float),
        }
    )
    tidy[COL.product_label] = "Sementes p/ semeadura (HS 1209)"
    tidy[COL.unit_price] = _unit_price(tidy[COL.value_usd], tidy[COL.weight_kg])
    return tidy.sort_values([COL.year, COL.reporter, COL.flow]).reset_index(drop=True)


def load_comtrade(data_dir: Path = DATA_DIR, include_world: bool = True) -> pd.DataFrame:
    raw = pd.read_csv(data_dir / RAW_FILES.comtrade, low_memory=False)
    validate_frame(raw, _COMTRADE_SPECS, RAW_FILES.comtrade)
    tidy = tidy_comtrade(raw, _partner_names(data_dir))
    if not include_world:
        tidy = tidy[tidy[COL.partner] != WORLD_LABEL].reset_index(drop=True)
    return tidy


def tidy_nasa_power(raw: pd.DataFrame) -> pd.DataFrame:
    climate_cols = ["T2M", "T2M_MAX", "T2M_MIN", "PRECTOTCORR", "ALLSKY_SFC_SW_DWN", "RH2M"]
    cleaned = raw[climate_cols].replace(NASA_MISSING_VALUE, np.nan)
    tidy = pd.DataFrame(
        {
            COL.date: pd.to_datetime(raw["data_YYYYMMDD"].astype(str), format="%Y%m%d"),
            COL.location: raw["local"],
        }
    )
    tidy = pd.concat([tidy, cleaned], axis=1)
    tidy["hemisphere"] = tidy[COL.location].map({k: v[0] for k, v in NASA_LOCATIONS.items()})
    tidy["country_iso2"] = tidy[COL.location].map({k: v[1] for k, v in NASA_LOCATIONS.items()})
    return tidy.sort_values([COL.location, COL.date]).reset_index(drop=True)


def load_nasa_power(data_dir: Path = DATA_DIR) -> pd.DataFrame:
    raw = pd.read_csv(data_dir / RAW_FILES.nasa_power)
    validate_frame(raw, _NASA_SPECS, RAW_FILES.nasa_power)
    return tidy_nasa_power(raw)
