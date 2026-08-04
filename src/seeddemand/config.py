from __future__ import annotations
from dataclasses import dataclass
from pathlib import Path
from typing import Final

PACKAGE_DIR: Final[Path] = Path(__file__).resolve().parent
REPO_ROOT: Final[Path] = PACKAGE_DIR.parent.parent
DATA_DIR: Final[Path] = REPO_ROOT / "base_de_dados"
OUTPUTS_DIR: Final[Path] = REPO_ROOT / "outputs"


@dataclass(frozen=True)
class RawFiles:
    comexstat: str = "comexstat_ncm1209_brasil.csv"
    nasa_power: str = "nasa_power_agroclima_diario.csv"


RAW_FILES: Final[RawFiles] = RawFiles()
NASA_MISSING_VALUE: Final[float] = -999.0
NCM_LABELS: Final[dict[int, str]] = {
    12091000: "Beterraba açucareira",
    12092100: "Alfafa",
    12092200: "Trevo",
    12092300: "Festuca",
    12092400: "Pasto-dos-prados",
    12092500: "Azevém",
    12092900: "Outras forrageiras",
    12093000: "Plantas herbáceas p/ flores",
    12099100: "Sementes de hortaliças",
    12099900: "Outras sementes",
}
NCM_VEGETABLE_SEEDS: Final[int] = 12099100
NASA_LOCATIONS: Final[dict[str, tuple[str, str]]] = {
    "Uberlandia_MG_BR": ("S", "BR"),
    "Petrolina_PE_BR": ("S", "BR"),
    "Bakersfield_CA_US": ("N", "US"),
    "Enkhuizen_NL": ("N", "NL"),
    "Bengaluru_IN": ("N", "IN"),
}


@dataclass(frozen=True)
class CanonicalColumns:
    date: str = "date"
    year: str = "year"
    month: str = "month"
    flow: str = "flow"
    reporter: str = "reporter"
    partner: str = "partner"
    product_code: str = "product_code"
    product_label: str = "product_label"
    state: str = "state"
    value_usd: str = "value_usd"
    weight_kg: str = "weight_kg"
    unit_price: str = "unit_price_usd_kg"
    location: str = "location"


COL: Final[CanonicalColumns] = CanonicalColumns()
